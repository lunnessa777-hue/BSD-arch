#!/usr/bin/env python3
"""Offline tolerance audit for the 2026-11-30 Besiktas-Galatasaray fixture.

Uses only committed gzip archives through app.py. No BSD API access.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as backend

TARGET_DATE = "2026-11-30"
HOME_TEAM = "Beşiktaş"
AWAY_TEAM = "Galatasaray"
CURRENT_TOLERANCE = 0.0068
TOLERANCES = (0.0005, 0.001, 0.0015, 0.002, 0.003, 0.004, 0.005, 0.0068, 0.0075, 0.01, 0.015, 0.02)
MIN_COVERAGE = 0.5
OUT_DIR = Path("reports/prediction_tolerance")


def parse_dt(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def odds_decimal(value: Any) -> Decimal | None:
    try:
        result = Decimal(str(value).strip().replace(",", "."))
        if not result.is_finite() or result <= 1:
            return None
        return result.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        return None


def _candidate_row(entry: dict, reference: dict[str, Decimal], total: int, min_common: int) -> dict | None:
    old = entry.get("markets") or {}
    rel_errors: list[float] = []
    abs_errors: list[float] = []
    exact = 0
    for identity, ref_price in reference.items():
        previous = old.get(identity)
        if not isinstance(previous, dict):
            continue
        price = odds_decimal(previous.get("price"))
        if price is None:
            continue
        difference = abs(ref_price - price)
        rel_errors.append(float(difference / ref_price))
        abs_errors.append(float(difference))
        exact += int(difference == 0)
    common = len(rel_errors)
    if common < min_common:
        return None
    return {
        "event_id": str(entry.get("event_id")),
        "date": entry.get("date"),
        "home_team": entry.get("home_team"),
        "away_team": entry.get("away_team"),
        "score": f'{entry.get("home_score")}-{entry.get("away_score")}',
        "league": entry.get("league"),
        "common": common,
        "coverage_pct": common / total * 100,
        "exact": exact,
        "mean_relative_error": sum(rel_errors) / common,
        "median_relative_error": sorted(rel_errors)[common // 2] if common % 2 else (
            sorted(rel_errors)[common // 2 - 1] + sorted(rel_errors)[common // 2]
        ) / 2,
        "mean_absolute_odds_difference": sum(abs_errors) / common,
        "max_relative_error": max(rel_errors),
    }


def rank_continuous(rows: list[dict]) -> list[dict]:
    return sorted(rows, key=lambda x: (
        x["mean_relative_error"], -x["coverage_pct"], -x["exact"], -x["common"], str(x.get("date") or "")
    ))


def rank_at_tolerance(rows: list[dict], tolerance: float, total_reference: int,
                      continuous_tiebreak: bool = False) -> list[dict]:
    ranked = []
    for row in rows:
        errors = row.get("_relative_errors", [])
        matched = sum(error <= tolerance for error in errors)
        common = row["common"]
        item = {k: v for k, v in row.items() if not k.startswith("_")}
        item["within_tolerance"] = matched
        item["match_pct"] = matched / common * 100
        item["adjusted_match_pct"] = matched / total_reference * 100
        ranked.append(item)
    if continuous_tiebreak:
        key = lambda x: (
            x["adjusted_match_pct"], x["match_pct"], -x["mean_relative_error"],
            x["exact"], x["common"], str(x.get("date") or "")
        )
    else:
        # Exact replica of the current Streamlit tie-break order.
        key = lambda x: (
            x["adjusted_match_pct"], x["match_pct"], x["exact"],
            x["common"], str(x.get("date") or "")
        )
    return sorted(ranked, key=key, reverse=True)


def build_candidate_rows(history: list[dict], reference: dict[str, Decimal], target_id: str,
                         target_kickoff: datetime) -> list[dict]:
    total = len(reference)
    min_common = max(1, math.ceil(total * MIN_COVERAGE))
    rows = []
    seen = set()
    for entry in history:
        event_id = str(entry.get("event_id"))
        if event_id == target_id or event_id in seen:
            continue
        seen.add(event_id)
        kickoff = parse_dt(entry.get("date"))
        # Retrospective evaluation must not see fixtures played at/after the target kickoff.
        if kickoff is None or kickoff >= target_kickoff:
            continue
        if entry.get("home_score") is None or entry.get("away_score") is None:
            continue
        row = _candidate_row(entry, reference, total, min_common)
        if row is None:
            continue
        errors = []
        for identity, ref_price in reference.items():
            previous = (entry.get("markets") or {}).get(identity)
            if not isinstance(previous, dict):
                continue
            price = odds_decimal(previous.get("price"))
            if price is not None:
                errors.append(float(abs(ref_price - price) / ref_price))
        row["_relative_errors"] = errors
        rows.append(row)
    return rows


def run_analysis() -> dict:
    targets = []
    home_key = backend.norm_name(HOME_TEAM)
    away_key = backend.norm_name(AWAY_TEAM)
    for event_file in sorted(backend.DATA_ROOT.rglob("events.json.gz")):
        if event_file.parent.name == "upcoming":
            continue
        events = backend.read_gzip_json(event_file)
        if not isinstance(events, list):
            continue
        for event in events:
            if not isinstance(event, dict):
                continue
            kickoff_value = backend.get_value(event, "event_date", "date", "kickoff_at")
            if not str(kickoff_value or "").startswith(TARGET_DATE):
                continue
            home, away = backend.event_sides(event)
            home_norm, away_norm = backend.norm_name(home), backend.norm_name(away)
            if home_key not in home_norm or away_key not in away_norm:
                continue
            event_id = backend.get_value(event, "id", "event_id")
            if event_id is None:
                continue
            odds_path = event_file.parent / "odds" / f"{event_id}.json.gz"
            if not odds_path.exists():
                continue
            targets.append({
                "id": event_id, "home_team": home, "away_team": away,
                "date": kickoff_value, "league": backend.event_league_name(event),
                "archive_type": "historical", "odds_path": odds_path,
            })
    if not targets:
        raise RuntimeError(f"Target fixture not found in archive by date/team substring: {HOME_TEAM} - {AWAY_TEAM} {TARGET_DATE}")
    target = targets[0]
    target_kickoff = parse_dt(target.get("date"))
    if target_kickoff is None:
        raise RuntimeError(f"Target kickoff is not parseable: {target.get('date')}")
    odds_rows = backend.read_gzip_json(target["odds_path"])
    markets = backend._consensus_rows(odds_rows, "opening_decimal_odds")
    reference = {
        identity: price
        for identity, item in markets.items()
        if (price := odds_decimal(item.get("price"))) is not None
    }
    if not reference:
        raise RuntimeError("Target fixture has no archived consensus opening odds.")
    history, stats = backend.historical_market_index()
    rows = build_candidate_rows(history, reference, str(target["id"]), target_kickoff)
    if not rows:
        raise RuntimeError("No eligible prior historical matches share at least 50% of target markets.")

    continuous = rank_continuous(rows)
    threshold_results = []
    for tolerance in TOLERANCES:
        legacy = rank_at_tolerance(rows, tolerance, len(reference), continuous_tiebreak=False)[:2]
        improved = rank_at_tolerance(rows, tolerance, len(reference), continuous_tiebreak=True)[:2]
        threshold_results.append({
            "tolerance": tolerance,
            "tolerance_pct": round(tolerance * 100, 4),
            "legacy_top_two": legacy,
            "continuous_top_two": improved,
            "legacy_both_are_1_1": len(legacy) == 2 and all(x["score"] == "1-1" for x in legacy),
            "continuous_both_are_1_1": len(improved) == 2 and all(x["score"] == "1-1" for x in improved),
            "legacy_has_1_1": any(x["score"] == "1-1" for x in legacy),
            "continuous_has_1_1": any(x["score"] == "1-1" for x in improved),
        })

    result = {
        "target": {
            "event_id": str(target["id"]),
            "home_team": target.get("home_team"),
            "away_team": target.get("away_team"),
            "date": target.get("date"),
            "actual_score": "1-1",
            "league": target.get("league"),
            "reference_market_count": len(reference),
            "current_app_tolerance": CURRENT_TOLERANCE,
            "minimum_coverage_pct": MIN_COVERAGE * 100,
        },
        "archive_index_stats": stats,
        "candidate_count_after_strict_pre_match_filter": len(rows),
        "continuous_distance_top_20": [
            {k: v for k, v in row.items() if not k.startswith("_")} for row in continuous[:20]
        ],
        "one_one_candidates_by_continuous_distance": [
            {k: v for k, v in row.items() if not k.startswith("_")}
            for row in continuous if row["score"] == "1-1"
        ][:20],
        "tolerance_grid": threshold_results,
        "method_note": (
            "All candidates are unique event IDs with known FT scores, at least 50% target-market coverage, "
            "and kickoff strictly before the target. Ranking uses odds only; scores are displayed after ranking. "
            "Odds are quantized to 0.001, matching the Streamlit app."
        ),
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Tahmin Skor tolerans denetimi",
        "",
        f"- Referans: {result['target']['home_team']} - {result['target']['away_team']} ({result['target']['date']})",
        f"- Arşiv event ID: {result['target']['event_id']}",
        f"- Referans pazar sayısı: {len(reference)}",
        f"- Geçerli tarihsel aday: {len(rows)}",
        f"- Mevcut tolerans: %{CURRENT_TOLERANCE * 100:.2f}",
        "- Filtre: yalnızca referans maçın başlama saatinden önce oynanmış maçlar; en az %50 pazar kapsamı.",
        "",
        "## Sürekli oran farkına göre en yakın 20 maç",
        "",
        "| Sıra | Skor | Ortalama göreli fark | Ortak pazar | Kapsama | Tam oran | Tarih | Maç |",
        "|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for i, row in enumerate(continuous[:20], 1):
        lines.append(
            f"| {i} | {row['score']} | %{row['mean_relative_error']*100:.4f} | {row['common']} | "
            f"%{row['coverage_pct']:.1f} | {row['exact']} | {row['date']} | "
            f"{row['home_team']} - {row['away_team']} |"
        )
    one_one_rows = [row for row in continuous if row["score"] == "1-1"][:10]
    lines += ["", "## En yakın 1-1 biten tarihsel maçlar", "",
              "| Sıra (1-1 adayları içinde) | Ortalama göreli fark | Ortak pazar | Kapsama | Tam oran | Tarih | Maç |",
              "|---:|---:|---:|---:|---:|---|---|"]
    for i, row in enumerate(one_one_rows, 1):
        lines.append(
            f"| {i} | %{row['mean_relative_error']*100:.4f} | {row['common']} | "
            f"%{row['coverage_pct']:.1f} | {row['exact']} | {row['date']} | "
            f"{row['home_team']} - {row['away_team']} |"
        )
    lines += ["", "## Tolerans taraması", "",
              "| Tolerans | Mevcut sıralama ilk iki | Sürekli fark bağlayıcılı ilk iki |",
              "|---:|---|---|"]
    for item in threshold_results:
        legacy_scores = ", ".join(x["score"] for x in item["legacy_top_two"]) or "—"
        continuous_scores = ", ".join(x["score"] for x in item["continuous_top_two"]) or "—"
        lines.append(f"| %{item['tolerance_pct']:.4f} | {legacy_scores} | {continuous_scores} |")
    lines += ["", "## Yöntem notu", "", result["method_note"], ""]
    (OUT_DIR / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({
        "target": result["target"],
        "candidate_count": len(rows),
        "continuous_top_two": result["continuous_distance_top_20"][:2],
        "continuous_top_ten": result["continuous_distance_top_20"][:10],
        "nearest_one_one_candidates": result["one_one_candidates_by_continuous_distance"][:10],
        "current_tolerance_legacy_top_two": next(x["legacy_top_two"] for x in threshold_results if x["tolerance"] == CURRENT_TOLERANCE),
        "current_tolerance_continuous_top_two": next(x["continuous_top_two"] for x in threshold_results if x["tolerance"] == CURRENT_TOLERANCE),
        "tolerance_grid": [
            {k: v for k, v in x.items() if k not in ("legacy_top_two", "continuous_top_two")}
            | {"legacy_scores": [y["score"] for y in x["legacy_top_two"]],
               "continuous_scores": [y["score"] for y in x["continuous_top_two"]]}
            for x in threshold_results
        ],
        "report": "reports/prediction_tolerance/report.md",
    }, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    run_analysis()
