#!/usr/bin/env python3
"""Offline walk-forward comparison for Tahmin Skor ranking.

Reads only the committed football archive. It never calls the BSD API.
For each scored fixture, its opening odds are used as the query; only scored
fixtures with a strictly earlier kickoff are eligible historical neighbours.

Baseline: the production Tahmin Skor rule (relative difference <= 0.0070, minimum 50% market
coverage, coverage-adjusted match rate ranking).

Experiment: the same eligibility and per-selection matching rule, but average
the matched share within each market family (market + period) so a family with
many lines/selections cannot dominate the ranking.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import app as backend

TOLERANCE = Decimal("0.0070")
MIN_COVERAGE = 0.50
TOP_K = (1, 3, 5, 10)
# Evenly spaced target sample keeps the walk-forward test bounded on large archives.
MAX_TARGETS = max(1, int(os.environ.get("BACKTEST_MAX_TARGETS", "500")))
OUTPUT_DIR = Path(os.environ.get("BACKTEST_OUTPUT_DIR", "backtest-results"))


def parse_datetime(value):
    if value in (None, ""):
        return None
    text = str(value).strip().replace("Z", "+00:00")
    try:
        result = datetime.fromisoformat(text)
    except ValueError:
        return None
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


def as_score(value):
    try:
        number = Decimal(str(value))
        if not number.is_finite() or number < 0 or number != number.to_integral_value():
            return None
        return int(number)
    except (InvalidOperation, TypeError, ValueError):
        return None


def odds_decimal(value):
    try:
        number = Decimal(str(value).strip().replace(",", "."))
        if not number.is_finite() or number <= 1:
            return None
        return number.quantize(Decimal("0.001"))
    except (InvalidOperation, TypeError, ValueError):
        return None


def market_family(identity):
    """Return a stable (market, period) family from app.py's identity JSON."""
    try:
        parts = json.loads(identity)
        if isinstance(parts, list) and len(parts) >= 2:
            return (str(parts[0]).strip().lower(), str(parts[1]).strip().lower())
    except (TypeError, ValueError, json.JSONDecodeError):
        pass
    return ("unknown", "unknown")


def opening_markets(entry):
    markets = {}
    for identity, item in (entry.get("markets") or {}).items():
        # Closing prices are explicitly separate in the production index.
        if identity.endswith("::closing"):
            continue
        price = odds_decimal(item.get("price"))
        if price is not None:
            markets[identity] = price
    return markets


def prepare_entries(history):
    """Parse odds, scores and dates once; the walk-forward loop reuses them."""
    prepared = []
    for entry in history:
        date_value = parse_datetime(entry.get("date"))
        home_score = as_score(entry.get("home_score"))
        away_score = as_score(entry.get("away_score"))
        markets = opening_markets(entry)
        if date_value is None or home_score is None or away_score is None or not markets:
            continue
        prepared.append({
            "entry": entry, "date_dt": date_value,
            "home_score": home_score, "away_score": away_score,
            "markets": markets,
        })
    prepared.sort(key=lambda item: item["date_dt"])
    return prepared


def select_target_sample(prepared):
    """Evenly sample targets across the archive while retaining all candidates."""
    if len(prepared) <= MAX_TARGETS:
        return prepared
    if MAX_TARGETS == 1:
        return [prepared[-1]]
    indexes = {
        round(i * (len(prepared) - 1) / (MAX_TARGETS - 1))
        for i in range(MAX_TARGETS)
    }
    return [prepared[i] for i in sorted(indexes)]


def ranked_candidates(target, all_entries):
    reference = target["markets"]
    total = len(reference)
    if not total:
        return [], 0
    min_common = max(1, math.ceil(total * MIN_COVERAGE))
    family_members = {}
    for identity in reference:
        family_members.setdefault(market_family(identity), []).append(identity)

    baseline_rows = []
    balanced_rows = []
    for candidate in all_entries:
        if candidate["date_dt"] >= target["date_dt"]:
            break
        old = candidate["markets"]
        common = exact = matched = 0
        matched_by_family = Counter()
        for identity, ref_price in reference.items():
            previous = old.get(identity)
            if previous is None:
                continue
            common += 1
            family = market_family(identity)
            difference = abs(ref_price - previous)
            if difference == Decimal("0.000"):
                exact += 1
            if difference <= TOLERANCE:
                matched += 1
                matched_by_family[family] += 1
        if common < min_common:
            continue

        raw_pct = matched / common * 100.0
        adjusted_pct = matched / total * 100.0
        family_scores = [
            matched_by_family[family] / len(identities)
            for family, identities in family_members.items()
        ]
        balanced_pct = sum(family_scores) / len(family_scores) * 100.0
        entry = candidate["entry"]
        row = {
            "event_id": entry.get("event_id"),
            "date": entry.get("date"),
            "home_team": entry.get("home_team") or "",
            "away_team": entry.get("away_team") or "",
            "score": f"{candidate['home_score']}-{candidate['away_score']}",
            "home_score": candidate["home_score"],
            "away_score": candidate["away_score"],
            "league": entry.get("league") or "",
            "baseline_match_pct": raw_pct,
            "baseline_adjusted_pct": adjusted_pct,
            "balanced_family_pct": balanced_pct,
            "coverage_pct": common / total * 100.0,
            "matched": matched,
            "exact": exact,
            "common": common,
            "target_market_count": total,
            "family_count": len(family_members),
        }
        baseline_rows.append(row)
        balanced_rows.append(row)

    baseline_rows.sort(
        key=lambda r: (r["baseline_adjusted_pct"], r["baseline_match_pct"],
                       r["exact"], r["common"], str(r["date"] or "")),
        reverse=True,
    )
    balanced_rows.sort(
        key=lambda r: (r["balanced_family_pct"], r["baseline_adjusted_pct"],
                       r["baseline_match_pct"], r["exact"], r["common"],
                       str(r["date"] or "")),
        reverse=True,
    )
    return (baseline_rows, balanced_rows), len(family_members)


def score_hit(ranked, actual_score, k):
    return any(row["score"] == actual_score for row in ranked[:k])


def first_correct_rank(ranked, actual_score):
    for index, row in enumerate(ranked, start=1):
        if row["score"] == actual_score:
            return index
    return ""


def pct(numerator, denominator):
    return round(100.0 * numerator / denominator, 2) if denominator else 0.0


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    history, archive_stats = backend.historical_market_index()
    prepared = prepare_entries(history)
    targets = select_target_sample(prepared)
    match_rows = []
    candidate_rows = []
    skipped_no_candidates = 0

    for index, target in enumerate(targets, start=1):
        rankings, family_count = ranked_candidates(target, prepared)
        if not rankings:
            skipped_no_candidates += 1
            continue
        baseline, balanced = rankings
        entry = target["entry"]
        actual = f"{target['home_score']}-{target['away_score']}"
        row = {
            "target_event_id": entry.get("event_id"),
            "target_date": entry.get("date"),
            "home_team": entry.get("home_team") or "",
            "away_team": entry.get("away_team") or "",
            "actual_score": actual,
            "league": entry.get("league") or "",
            "target_markets": len(target["markets"]),
            "market_families": family_count,
            "eligible_prior_candidates": len(baseline),
            "baseline_top1_score": baseline[0]["score"],
            "balanced_top1_score": balanced[0]["score"],
            "baseline_first_correct_rank": first_correct_rank(baseline, actual),
            "balanced_first_correct_rank": first_correct_rank(balanced, actual),
        }
        for k in TOP_K:
            row[f"baseline_score_hit_top{k}"] = int(score_hit(baseline, actual, k))
            row[f"balanced_score_hit_top{k}"] = int(score_hit(balanced, actual, k))
        match_rows.append(row)

        for model_name, ranked in (("baseline", baseline), ("balanced_families", balanced)):
            for rank, candidate in enumerate(ranked[:10], start=1):
                candidate_rows.append({
                    "model": model_name, "rank": rank,
                    "target_event_id": entry.get("event_id"),
                    "target_date": entry.get("date"),
                    "target_match": f"{entry.get('home_team') or ''} - {entry.get('away_team') or ''}",
                    "actual_score": actual, **candidate,
                })
        if index % 50 == 0:
            print(f"Processed {index}/{len(targets)} sampled target fixtures...")

    evaluated = len(match_rows)
    aggregate = {
        "archive_event_files": archive_stats.get("event_files", 0),
        "archive_events_seen": archive_stats.get("events_seen", 0),
        "indexed_events_with_markets": archive_stats.get("indexed", 0),
        "scored_targets_with_opening_odds": len(prepared),
        "sampled_targets": len(targets),
        "max_target_sample": MAX_TARGETS,
        "evaluated_targets": evaluated,
        "targets_without_eligible_prior_candidates": skipped_no_candidates,
        "tolerance": str(TOLERANCE),
        "minimum_market_coverage_pct": MIN_COVERAGE * 100,
        "method": "Strict walk-forward; opening odds only; candidate kickoff strictly before target kickoff.",
        "results": {},
    }
    for k in TOP_K:
        base_hits = sum(r[f"baseline_score_hit_top{k}"] for r in match_rows)
        balanced_hits = sum(r[f"balanced_score_hit_top{k}"] for r in match_rows)
        aggregate["results"][f"top_{k}"] = {
            "baseline_hits": base_hits,
            "baseline_hit_rate_pct": pct(base_hits, evaluated),
            "balanced_family_hits": balanced_hits,
            "balanced_family_hit_rate_pct": pct(balanced_hits, evaluated),
            "difference_percentage_points": round(
                pct(balanced_hits, evaluated) - pct(base_hits, evaluated), 2
            ),
        }

    match_csv = OUTPUT_DIR / "match_results.csv"
    candidate_csv = OUTPUT_DIR / "top10_candidates.csv"
    summary_json = OUTPUT_DIR / "summary.json"
    summary_md = OUTPUT_DIR / "summary.md"
    if match_rows:
        with match_csv.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(match_rows[0].keys()))
            writer.writeheader()
            writer.writerows(match_rows)
    else:
        match_csv.write_text("No eligible target fixtures.\n", encoding="utf-8")
    if candidate_rows:
        with candidate_csv.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(candidate_rows[0].keys()))
            writer.writeheader()
            writer.writerows(candidate_rows)
    else:
        candidate_csv.write_text("No eligible candidates.\n", encoding="utf-8")
    summary_json.write_text(json.dumps(aggregate, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Tahmin Skor — Walk-forward backtest", "",
        f"- Arşivdeki maç dosyası: {aggregate['archive_event_files']}",
        f"- İndekslenen maç: {aggregate['indexed_events_with_markets']}",
        f"- Skoru ve açılış oranı olan hedef maç: {len(prepared)}",
        f"- Testte kullanılan hedef örneklemi: {len(targets)} (arşiv tarih aralığına eşit dağıtılmış)",
        f"- Değerlendirilen hedef maç: {evaluated}",
        f"- Önceki uygun komşusu bulunmayan hedef: {skipped_no_candidates}",
        f"- Eşleşme toleransı: oransal {TOLERANCE} (iki yönlü)",
        "- Aday koşulu: en az %50 ortak pazar; aday maç hedef maçtan kesinlikle daha eski.",
        "- Yeni kural: her pazar ailesi (market + period) eşit ağırlıklı; aile içindeki eksik seçimler eşleşme sayılmaz.",
        "", "| Ölçüt | Mevcut yöntem | Pazar ailesi dengeli | Fark (puan) |",
        "|---|---:|---:|---:|",
    ]
    for k in TOP_K:
        result = aggregate["results"][f"top_{k}"]
        lines.append(
            f"| Gerçek skor ilk {k} komşuda | {result['baseline_hit_rate_pct']:.2f}% "
            f"({result['baseline_hits']}/{evaluated}) | {result['balanced_family_hit_rate_pct']:.2f}% "
            f"({result['balanced_family_hits']}/{evaluated}) | {result['difference_percentage_points']:+.2f} |"
        )
    lines += [
        "", "## Yöntem ve sınırlamalar", "",
        "Bu test BSD API'sine bağlanmaz; yalnızca depodaki arşivi okur. Hedef maçın açılış oranları sorgu olarak kullanılır. "
        "Aday maçlar yalnızca hedef maçın başlama zamanından önceki maçlardır ve kendi açılış oranlarıyla sıralanır. "
        "Skor, sıralama puanına katılmaz; yalnızca sonuç doğrulamasında kullanılır.", "",
        f"Hedef maçlar arşiv tarih aralığına eşit dağıtılmış en fazla {MAX_TARGETS} maçlık bir örneklemdir; aday havuzunda tüm uygun geçmiş maçlar kullanılır. "
        "Sonuçlar tahmin olasılığı değildir. Arşiv dönemi kısa veya örneklem küçükse başarı farkı güvenilir genelleme için yeterli olmayabilir. "
        "Yeni kural mevcut yöntemi ancak daha geniş ve ileri-zamanlı testlerde tutarlı biçimde geçerse ana uygulamaya alınmalıdır.",
    ]
    summary_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nWrote: {match_csv}, {candidate_csv}, {summary_json}, {summary_md}")


if __name__ == "__main__":
    main()
