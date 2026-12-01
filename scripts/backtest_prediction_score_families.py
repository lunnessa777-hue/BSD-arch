#!/usr/bin/env python3
"""Offline, chronological, multi-league backtest for Tahmin Skor.

Only committed archive data is read. No BSD API calls are made.
Scores are excluded from all candidate-ranking features and used only for evaluation.
"""
from __future__ import annotations

import csv
import json
import math
import os
import random
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as backend

TOLERANCES = (0.0068, 0.0070)
# Broad empirical sweep; thresholds are relative odds differences, not odds points.
TOLERANCE_GRID = (0.001, 0.002, 0.003, 0.005, 0.0075, 0.01, 0.015, 0.02, 0.03, 0.05)
MIN_COVERAGE = 0.50
TOP_K = (1, 3, 5, 10)
MAX_TARGETS = max(1, int(os.environ.get("BACKTEST_MAX_TARGETS", "500")))
OUTPUT_DIR = Path(os.environ.get("BACKTEST_OUTPUT_DIR", "backtest-results"))
METHODS = ("raw_relative", "symmetric_log", "family_relative", "family_js", "family_js_penalty")


def parse_datetime(value):
    if value in (None, ""):
        return None
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def as_score(value):
    try:
        n = Decimal(str(value))
        if not n.is_finite() or n < 0 or n != n.to_integral_value():
            return None
        return int(n)
    except (InvalidOperation, TypeError, ValueError):
        return None


def odds_decimal(value):
    try:
        n = Decimal(str(value).strip().replace(",", "."))
        if not n.is_finite() or n <= 1:
            return None
        return n.quantize(Decimal("0.001"))
    except (InvalidOperation, TypeError, ValueError):
        return None


def market_family(identity):
    """Family = market + period + line; outcome and push remain selections."""
    try:
        parts = json.loads(identity)
        if isinstance(parts, list) and len(parts) >= 5:
            return (str(parts[0]).strip().lower(), str(parts[1]).strip().lower(),
                    str(parts[2]).strip().lower()), f"{parts[3]}|{parts[4]}"
    except (TypeError, ValueError, json.JSONDecodeError):
        pass
    return ("unknown", "unknown", "unknown"), str(identity)


def opening_markets(entry):
    result = {}
    for identity, item in (entry.get("markets") or {}).items():
        if identity.endswith("::closing"):
            continue
        price = odds_decimal(item.get("price"))
        if price is not None:
            result[identity] = price
    return result


def prepare_entries(history):
    prepared = []
    for entry in history:
        dt = parse_datetime(entry.get("date"))
        hs, aws = as_score(entry.get("home_score")), as_score(entry.get("away_score"))
        markets = opening_markets(entry)
        if dt is None or hs is None or aws is None or not markets:
            continue
        families = defaultdict(dict)
        for identity, price in markets.items():
            family, outcome = market_family(identity)
            families[family][outcome] = price
        prepared.append({
            "entry": entry, "date_dt": dt, "home_score": hs, "away_score": aws,
            "markets": markets, "families": dict(families),
            "league": str(entry.get("league") or "Unknown league"),
        })
    prepared.sort(key=lambda x: (x["date_dt"], str(x["entry"].get("event_id"))))
    return prepared


def select_target_sample(prepared):
    if len(prepared) <= MAX_TARGETS:
        return prepared
    if MAX_TARGETS == 1:
        return [prepared[-1]]
    indexes = {round(i * (len(prepared) - 1) / (MAX_TARGETS - 1)) for i in range(MAX_TARGETS)}
    return [prepared[i] for i in sorted(indexes)]


def js_distance(p, q):
    """Square-root Jensen-Shannon divergence, normalized to [0, 1]."""
    eps = 1e-15
    p_sum, q_sum = sum(p), sum(q)
    if p_sum <= 0 or q_sum <= 0:
        return None
    p = [max(eps, x / p_sum) for x in p]
    q = [max(eps, x / q_sum) for x in q]
    m = [(a + b) / 2 for a, b in zip(p, q)]
    kl_pm = sum(a * math.log(a / c) for a, c in zip(p, m))
    kl_qm = sum(b * math.log(b / c) for b, c in zip(q, m))
    return math.sqrt(max(0.0, (kl_pm + kl_qm) / (2 * math.log(2))))


def compare_candidate(target, candidate):
    ref = target["markets"]
    old = candidate["markets"]
    total = len(ref)
    common_pairs = [(identity, price, old[identity]) for identity, price in ref.items() if identity in old]
    common = len(common_pairs)
    if common < max(1, math.ceil(total * MIN_COVERAGE)):
        return None

    rel_errors, log_errors, abs_errors = [], [], []
    exact = 0
    matched = {tol: 0 for tol in TOLERANCES}
    matched_grid = {tol: 0 for tol in TOLERANCE_GRID}
    for _, ref_price, old_price in common_pairs:
        rel = abs(float(old_price / ref_price) - 1.0)
        log_err = abs(math.log(float(old_price / ref_price)))
        rel_errors.append(rel)
        log_errors.append(log_err)
        abs_errors.append(abs(float(old_price - ref_price)))
        exact += int(old_price == ref_price)
        for tol in TOLERANCES:
            matched[tol] += int(rel <= tol)
        for tol in TOLERANCE_GRID:
            matched_grid[tol] += int(rel <= tol)

    ref_families = target["families"]
    old_families = candidate["families"]
    family_rel, family_log, family_js = [], [], []
    family_hits = 0
    for family, ref_outcomes in ref_families.items():
        old_outcomes = old_families.get(family, {})
        shared = sorted(set(ref_outcomes) & set(old_outcomes))
        if not shared:
            continue
        family_hits += 1
        rels, logs = [], []
        for outcome in shared:
            a, b = ref_outcomes[outcome], old_outcomes[outcome]
            rels.append(abs(float(b / a) - 1.0))
            logs.append(abs(math.log(float(b / a))))
        family_rel.append(sum(rels) / len(rels))
        family_log.append(sum(logs) / len(logs))
        # Probability-vector comparison is valid only with at least two shared outcomes.
        if len(shared) >= 2:
            p = [1.0 / float(ref_outcomes[o]) for o in shared]
            q = [1.0 / float(old_outcomes[o]) for o in shared]
            distance = js_distance(p, q)
            if distance is not None:
                family_js.append(distance)

    family_count = len(ref_families)
    family_coverage = family_hits / family_count if family_count else 0.0
    js_family_coverage = len(family_js) / family_count if family_count else 0.0
    selection_coverage = common / total
    mean_rel = sum(rel_errors) / common
    mean_log = sum(log_errors) / common
    mean_abs = sum(abs_errors) / common
    mean_family_rel = sum(family_rel) / len(family_rel) if family_rel else float("inf")
    mean_family_log = sum(family_log) / len(family_log) if family_log else float("inf")
    mean_family_js = sum(family_js) / len(family_js) if family_js else float("inf")

    row = {
        "event_id": str(candidate["entry"].get("event_id")),
        "date": candidate["entry"].get("date"),
        "home_team": candidate["entry"].get("home_team") or "",
        "away_team": candidate["entry"].get("away_team") or "",
        "score": f"{candidate['home_score']}-{candidate['away_score']}",
        "home_score": candidate["home_score"], "away_score": candidate["away_score"],
        "league": candidate["league"],
        "common": common, "target_markets": total,
        "coverage_pct": selection_coverage * 100,
        "family_coverage_pct": family_coverage * 100,
        "js_family_coverage_pct": js_family_coverage * 100,
        "exact": exact,
        "match_pct_0068": matched[0.0068] / common * 100,
        "adjusted_pct_0068": matched[0.0068] / total * 100,
        "match_pct_0070": matched[0.0070] / common * 100,
        "adjusted_pct_0070": matched[0.0070] / total * 100,
        "mean_relative_error": mean_rel,
        "mean_log_error": mean_log,
        "relative_error_p50": sorted(rel_errors)[int(0.50 * (common - 1))],
        "relative_error_p75": sorted(rel_errors)[int(0.75 * (common - 1))],
        "relative_error_p90": sorted(rel_errors)[int(0.90 * (common - 1))],
        "tolerance_match_pct_grid": {
            f"{tol:.4f}": matched_grid[tol] / common * 100.0 for tol in TOLERANCE_GRID
        },
        "mean_absolute_odds_difference": mean_abs,
        "family_mean_relative_error": mean_family_rel,
        "family_mean_log_error": mean_family_log,
        "family_js_distance": mean_family_js,
    }
    return row


def rank_candidates(target, prepared):
    rows = []
    for candidate in prepared:
        if candidate["date_dt"] >= target["date_dt"]:
            break
        row = compare_candidate(target, candidate)
        if row is not None:
            rows.append(row)

    # Scores are deliberately not referenced in any ranking key.
    ranks = {
        "raw_relative": sorted(rows, key=lambda r: (
            r["mean_relative_error"], -r["coverage_pct"], -r["exact"], -r["common"], r["date"] or ""
        )),
        "symmetric_log": sorted(rows, key=lambda r: (
            r["mean_log_error"], -r["coverage_pct"], -r["exact"], -r["common"], r["date"] or ""
        )),
        "family_relative": sorted(rows, key=lambda r: (
            r["family_mean_relative_error"], -r["family_coverage_pct"],
            -r["coverage_pct"], -r["exact"], r["date"] or ""
        )),
        "family_js": sorted(rows, key=lambda r: (
            r["family_js_distance"], -r["js_family_coverage_pct"],
            -r["coverage_pct"], -r["exact"], r["date"] or ""
        )),
        "family_js_penalty": sorted(rows, key=lambda r: (
            r["family_js_distance"] + 0.10 * (1 - r["js_family_coverage_pct"] / 100)
            + 0.05 * (1 - r["coverage_pct"] / 100),
            -r["js_family_coverage_pct"], -r["coverage_pct"], -r["exact"], r["date"] or ""
        )),
    }
    return ranks


def score_error(row, actual_home, actual_away):
    return abs(row["home_score"] - actual_home) + abs(row["away_score"] - actual_away)


def evaluate_ranked(ranked, target):
    ah, aa = target["home_score"], target["away_score"]
    actual = f"{ah}-{aa}"
    result = {"top1_score": ranked[0]["score"], "top1_error": score_error(ranked[0], ah, aa)}
    for k in TOP_K:
        top = ranked[:k]
        result[f"hit_top{k}"] = int(any(r["score"] == actual for r in top))
        result[f"best_error_top{k}"] = min(score_error(r, ah, aa) for r in top)
    result["first_correct_rank"] = next((i for i, r in enumerate(ranked, 1) if r["score"] == actual), "")
    return result


def aggregate_metrics(rows):
    n = len(rows)
    out = {"n": n}
    for method in METHODS:
        method_rows = [r for r in rows if method in r["methods"]]
        for k in TOP_K:
            hits = sum(r["methods"][method][f"hit_top{k}"] for r in method_rows)
            out[f"{method}_hit_top{k}_pct"] = round(100 * hits / n, 2) if n else 0.0
        errors = [r["methods"][method]["top1_error"] for r in method_rows]
        out[f"{method}_top1_goal_error"] = round(sum(errors) / len(errors), 4) if errors else None
        out[f"{method}_best_error_top3"] = round(
            sum(r["methods"][method]["best_error_top3"] for r in method_rows) / len(method_rows), 4
        ) if method_rows else None
    return out


def paired_bootstrap_comparisons(rows, samples=3000, seed=20261201):
    """Paired target-level bootstrap: positive values favor the challenger."""
    if not rows:
        return {}
    rng = random.Random(seed)
    baseline = "raw_relative"
    comparisons = {}
    metrics = {
        "hit_top3": lambda result: float(result["hit_top3"]),
        "hit_top5": lambda result: float(result["hit_top5"]),
        # Positive means lower top-1 goal error than the current method.
        "top1_goal_error_improvement": lambda result: -float(result["top1_error"]),
    }
    for method in METHODS:
        if method == baseline:
            continue
        comparisons[method] = {}
        for metric, getter in metrics.items():
            paired = []
            for row in rows:
                if baseline not in row["methods"] or method not in row["methods"]:
                    continue
                paired.append(getter(row["methods"][method]) - getter(row["methods"][baseline]))
            if not paired:
                comparisons[method][metric] = {"mean_difference": None, "ci95_low": None, "ci95_high": None}
                continue
            boot = []
            n = len(paired)
            for _ in range(samples):
                boot.append(sum(paired[rng.randrange(n)] for _ in range(n)) / n)
            boot.sort()
            comparisons[method][metric] = {
                "n": n,
                "mean_difference": round(sum(paired) / n, 6),
                "ci95_low": round(boot[int(0.025 * (samples - 1))], 6),
                "ci95_high": round(boot[int(0.975 * (samples - 1))], 6),
            }
    return comparisons


def aggregate_display_metrics(candidate_records, target_ids):
    """Average the exact fields shown in Tahmin Skor for top-1 and top-2 analogues."""
    selected = [r for r in candidate_records if r["target_event_id"] in target_ids and r["rank"] <= 2]
    output = {}
    fields = (
        "match_pct_0068", "adjusted_pct_0068", "match_pct_0070", "adjusted_pct_0070",
        "coverage_pct", "family_coverage_pct", "mean_relative_error",
        "mean_absolute_odds_difference",
    )
    for method in METHODS:
        method_rows = [r for r in selected if r["method"] == method]
        output[method] = {"candidate_rows": len(method_rows)}
        for field in fields:
            values = [float(r[field]) for r in method_rows if r.get(field) is not None]
            output[method][field] = round(sum(values) / len(values), 5) if values else None
    return output


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    history, archive_stats = backend.historical_market_index()
    prepared = prepare_entries(history)
    targets = select_target_sample(prepared)
    split = max(1, min(len(targets) - 1, int(len(targets) * 0.70))) if len(targets) > 1 else len(targets)
    records, candidate_records = [], []
    skipped = 0

    for idx, target in enumerate(targets):
        ranks = rank_candidates(target, prepared)
        if not ranks["raw_relative"]:
            skipped += 1
            continue
        entry = target["entry"]
        actual = f"{target['home_score']}-{target['away_score']}"
        methods = {name: evaluate_ranked(ranks[name], target) for name in METHODS}
        records.append({
            "target_event_id": str(entry.get("event_id")),
            "target_date": entry.get("date"),
            "home_team": entry.get("home_team") or "",
            "away_team": entry.get("away_team") or "",
            "actual_score": actual,
            "league": target["league"],
            "target_market_count": len(target["markets"]),
            "eligible_prior_candidates": len(ranks["raw_relative"]),
            "methods": methods,
        })
        for method in METHODS:
            for rank, candidate in enumerate(ranks[method][:10], 1):
                candidate_records.append({
                    "method": method, "rank": rank,
                    "target_event_id": str(entry.get("event_id")),
                    "target_date": entry.get("date"),
                    "target_match": f"{entry.get('home_team') or ''} - {entry.get('away_team') or ''}",
                    "actual_score": actual, **candidate,
                })
        if (idx + 1) % 50 == 0:
            print(f"Processed {idx + 1}/{len(targets)} target fixtures...")

    # The split is chronological because targets are date-sorted before sampling.
    evaluated_dates = [parse_datetime(r["target_date"]) for r in records]
    split_date = parse_datetime(targets[split]["entry"].get("date")) if split < len(targets) else None
    train = [r for r in records if split_date is not None and parse_datetime(r["target_date"]) < split_date]
    test = [r for r in records if split_date is None or parse_datetime(r["target_date"]) >= split_date]
    if not train and records:
        train = records[:max(1, int(len(records) * 0.70))]
        test = records[len(train):]

    league_test = defaultdict(list)
    for row in test:
        league_test[row["league"]].append(row)

    holdout_target_ids = {str(r["target_event_id"]) for r in test}
    summary = {
        "archive": archive_stats,
        "holdout_display_metrics_top_two": aggregate_display_metrics(candidate_records, holdout_target_ids),
        "indexed_history_entries": len(history),
        "scored_entries_with_opening_odds": len(prepared),
        "sampled_targets": len(targets),
        "evaluated_targets": len(records),
        "skipped_without_prior_candidates": skipped,
        "chronological_train_targets": len(train),
        "chronological_test_targets": len(test),
        "holdout_start": split_date.isoformat() if split_date else None,
        "max_target_sample": MAX_TARGETS,
        "minimum_selection_coverage_pct": MIN_COVERAGE * 100,
        "tolerances_diagnostic_only": list(TOLERANCES),
        "ranking_methods": list(METHODS),
        "train_metrics": aggregate_metrics(train),
        "holdout_metrics": aggregate_metrics(test),
        "paired_bootstrap_vs_raw_relative": paired_bootstrap_comparisons(test),
        "holdout_league_metrics": {
            league: aggregate_metrics(rows) for league, rows in sorted(league_test.items())
            if len(rows) >= 10
        },
        "note": (
            "Walk-forward only: candidate kickoff strictly precedes target kickoff; exact same kickoff timestamps are excluded. "
            "Scores are not used in ranking. The 0.0068 and 0.0070 thresholds affect match-rate display only, not continuous ranking."
        ),
    }

    match_path = OUTPUT_DIR / "match_results.jsonl"
    with match_path.open("w", encoding="utf-8") as f:
        for row in records:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    cand_path = OUTPUT_DIR / "top10_candidates.csv"
    if candidate_records:
        with cand_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(candidate_records[0].keys()))
            writer.writeheader()
            writer.writerows(candidate_records)
    (OUTPUT_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Tahmin Skor — çok ligli walk-forward backtest", "",
        f"- Arşivdeki skor + açılış oranı olan maç: {len(prepared)}",
        f"- Örneklenen hedef maç: {len(targets)}; değerlendirilen: {len(records)}; atlanan: {skipped}",
        f"- Kronolojik eğitim/test: {len(train)} / {len(test)}; holdout başlangıcı: {summary['holdout_start']}",
        "- Aday maçlar hedef maçtan kesinlikle önce; aynı başlama zamanı olanlar dışarıda.",
        "- Skorlar sıralama formülüne girmez; yalnızca test sonucunu ölçmek için kullanılır.",
        "- Toleranslar 0.0068 ve 0.0070: eşleşme yüzdesi teşhisi; sürekli sıralamayı değiştirmez.", "",
        "## Holdout sonuçları", "",
        "| Formül | İlk 1 skor isabeti | İlk 3 skor isabeti | İlk 5 skor isabeti | İlk 10 skor isabeti | İlk 1 gol hatası | İlk 3 en iyi gol hatası |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    hm = summary["holdout_metrics"]
    for method in METHODS:
        lines.append(
            f"| {method} | {hm.get(method+'_hit_top1_pct',0):.2f}% | {hm.get(method+'_hit_top3_pct',0):.2f}% | "
            f"{hm.get(method+'_hit_top5_pct',0):.2f}% | {hm.get(method+'_hit_top10_pct',0):.2f}% | "
            f"{hm.get(method+'_top1_goal_error',0):.4f} | {hm.get(method+'_best_error_top3',0):.4f} |"
        )
    lines += ["", "## Mevcut formüle karşı eşleştirilmiş bootstrap (%95 GA)", "",
              "Pozitif fark, ilgili yöntemin mevcut raw_relative yönteminden daha iyi olduğunu gösterir. Skor isabetinde oran puanı; gol hatasında daha düşük hata esas alınır.", "",
              "| Formül | İlk 3 isabet farkı | İlk 5 isabet farkı | İlk aday gol hatası iyileşmesi |",
              "|---|---:|---:|---:|"]
    for method, metrics in summary["paired_bootstrap_vs_raw_relative"].items():
        def ci_text(item):
            if item.get("mean_difference") is None:
                return "—"
            return f"{item['mean_difference']:+.4f} [{item['ci95_low']:+.4f}, {item['ci95_high']:+.4f}]"
        lines.append(f"| {method} | {ci_text(metrics['hit_top3'])} | {ci_text(metrics['hit_top5'])} | {ci_text(metrics['top1_goal_error_improvement'])} |")
    lines += ["", "## Tahmin Skor tablosundaki alanlar — holdout ilk iki analog ortalaması", "",
              "| Formül | Eşleşme % (0.68) | Düzeltilmiş % (0.68) | Eşleşme % (0.70) | Düzeltilmiş % (0.70) | Pazar kapsama % | Aile kapsama % | Ort. göreli fark | Ort. mutlak oran farkı |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for method in METHODS:
        m = summary["holdout_display_metrics_top_two"][method]
        def fmt(key, pct=False):
            value = m.get(key)
            return "—" if value is None else (f"{value:.2f}%" if pct else f"{value:.5f}")
        lines.append(
            f"| {method} | {fmt('match_pct_0068', True)} | {fmt('adjusted_pct_0068', True)} | "
            f"{fmt('match_pct_0070', True)} | {fmt('adjusted_pct_0070', True)} | "
            f"{fmt('coverage_pct', True)} | {fmt('family_coverage_pct', True)} | "
            f"{fmt('mean_relative_error')} | {fmt('mean_absolute_odds_difference')} |"
        )
    lines += ["", "## Lig bazında holdout", "",
              "| Lig | Maç | Raw rel. ilk 3 | Family rel. ilk 3 | Family JS ilk 3 | JS + kapsama cezası ilk 3 |",
              "|---|---:|---:|---:|---:|---:|"]
    for league, metrics in sorted(summary["holdout_league_metrics"].items(), key=lambda x: -x[1]["n"]):
        lines.append(
            f"| {league} | {metrics['n']} | {metrics.get('raw_relative_hit_top3_pct',0):.2f}% | "
            f"{metrics.get('family_relative_hit_top3_pct',0):.2f}% | "
            f"{metrics.get('family_js_hit_top3_pct',0):.2f}% | "
            f"{metrics.get('family_js_penalty_hit_top3_pct',0):.2f}% |"
        )
    lines += ["", "## Yöntemler", "",
              "- raw_relative: mevcut sürekli ortalama göreli oran farkı.",
              "- symmetric_log: oran oranının mutlak log farkı; oran yönü asimetrisini azaltır.",
              "- family_relative: market + periyot + çizgi ailelerini eşit ağırlıklandırır.",
              "- family_js: her ailede ortak sonuçların normalize edilmiş implied-probability dağılımını Jensen–Shannon uzaklığıyla karşılaştırır.",
              "- family_js_penalty: family_js uzaklığına eksik aile (%10) ve eksik seçim kapsaması (%5) cezası ekler.",
              "", "Bu sonuçlar tek başına üretime alma gerekçesi değildir. Yeni yöntem holdout ve lig alt gruplarında mevcut yöntemi tutarlı biçimde geçmelidir.",
              "Arşiv kapsamı ve lig başına örnek sayısı sınırlıysa sonuçlar kesin genelleme kanıtı değildir.", ""]
    (OUTPUT_DIR / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
