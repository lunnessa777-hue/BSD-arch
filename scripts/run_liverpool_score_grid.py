#!/usr/bin/env python3
"""Run 105 distinct, coverage-controlled Liverpool-Manchester United odds configurations."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app as backend

EVENT_ID = "209641"
HOME, AWAY, ACTUAL_SCORE = "Liverpool", "Manchester United", "4-0"
MIN_ODDS = 1.10
COVERAGE_LEVELS = (50, 60, 70, 80, 90)
TOLERANCE_LEVELS = (1, 2, 3, 4, 5)


def score_text(entry):
    try:
        return f"{int(float(entry.get('home_score')))}-{int(float(entry.get('away_score')))}"
    except (TypeError, ValueError):
        return "?"


def usable(markets):
    """Exclude very short prices, matching the production comparison floor."""
    return {
        key: item for key, item in markets.items()
        if float(item.get("price", 0) or 0) >= MIN_ODDS
    }


def target_snapshots():
    opening = usable(backend.get_archived_market_odds(EVENT_ID, "historical"))
    path = next(
        (p for p in backend.DATA_ROOT.rglob(f"{EVENT_ID}.json.gz") if p.parent.name == "odds"),
        None,
    )
    if path is None:
        raise SystemExit(f"Odds file missing for {EVENT_ID}")
    rows = backend.read_gzip_json(path)
    closing = usable(backend._consensus_rows(rows, "closing_decimal_odds"))
    return opening, closing


def select_mode(mode, opening, closing):
    close_map = {f"{key}::closing": value for key, value in closing.items()}
    if mode == "opening":
        return opening, "Opening consensus odds only"
    if mode == "closing":
        return close_map, "Closing consensus odds only"
    if mode == "paired":
        shared = set(opening) & set(closing)
        paired = {key: opening[key] for key in shared}
        paired.update({f"{key}::closing": closing[key] for key in shared})
        return paired, "Both opening and closing observations, for markets present in both"
    if mode == "exact":
        combined = dict(opening)
        combined.update(close_map)
        return combined, "Exact price equality; tolerance axis does not apply"
    combined = dict(opening)
    combined.update(close_map)
    return combined, "All available opening and closing consensus observations"


def evaluate(current, history, mode, tolerance_pct, coverage_pct):
    total = len(current)
    if total == 0:
        return []
    min_common = math.ceil(total * coverage_pct / 100.0)
    candidates = []
    for entry in history:
        if str(entry.get("event_id")) == EVENT_ID:
            continue
        if entry.get("home_score") is None or entry.get("away_score") is None:
            continue
        common = exact = within = 0
        old = entry["markets"]
        for identity, item in current.items():
            previous = old.get(identity)
            if previous is None:
                continue
            try:
                ref_price = float(item["price"])
                old_price = float(previous["price"])
            except (TypeError, ValueError, KeyError):
                continue
            if ref_price < MIN_ODDS or old_price <= 1:
                continue
            common += 1
            is_exact = abs(old_price - ref_price) < 1e-12
            exact += int(is_exact)
            if mode == "exact":
                within += int(is_exact)
            else:
                within += int(abs(old_price / ref_price - 1.0) <= tolerance_pct / 100.0)
        if common < min_common:
            continue
        candidates.append({
            "match_pct": within / total * 100.0,
            "match_rate_on_common_pct": within / common * 100.0,
            "exact": exact,
            "within": within,
            "common": common,
            "coverage_pct": common / total * 100.0,
            "entry": entry,
        })
    candidates.sort(
        key=lambda c: (
            c["match_pct"], c["coverage_pct"], c["match_rate_on_common_pct"], c["within"], c["exact"],
            str(c["entry"].get("date") or ""),
        ),
        reverse=True,
    )
    top = []
    for rank, candidate in enumerate(candidates[:2], 1):
        entry = candidate["entry"]
        top.append({
            "rank": rank,
            "predicted_score": score_text(entry),
            "match_pct": round(candidate["match_pct"], 3),
            "match_rate_on_common_pct": round(candidate["match_rate_on_common_pct"], 3),
            "coverage_pct": round(candidate["coverage_pct"], 3),
            "within_tolerance": candidate["within"],
            "exact_odds": candidate["exact"],
            "common_markets": candidate["common"],
            "event_id": entry.get("event_id"),
            "home_team": entry.get("home_team"),
            "away_team": entry.get("away_team"),
            "date": entry.get("date"),
            "league": entry.get("league"),
        })
    return min_common, len(candidates), top


def main():
    opening, closing = target_snapshots()
    history, stats = backend.historical_market_index()
    modes = ("opening", "closing", "paired", "exact", "all")
    labels = {
        "opening": "Açılış oranları",
        "closing": "Kapanış oranları",
        "paired": "Açılış + kapanış (eşleşik çift)",
        "exact": "Tam oran (birebir)",
        "all": "Tüm mevcut consensus oranları (açılış + kapanış)",
    }
    results = []
    for mode in modes:
        current, description = select_mode(mode, opening, closing)
        coverage_levels = COVERAGE_LEVELS
        tolerance_levels = (None,) if mode == "exact" else TOLERANCE_LEVELS
        for tolerance_pct in tolerance_levels:
            for coverage_pct in coverage_levels:
                evaluated = evaluate(current, history, mode, tolerance_pct, coverage_pct)
                if not evaluated:
                    min_common, candidate_count, top = 0, 0, []
                else:
                    min_common, candidate_count, top = evaluated
                results.append({
                    "mode": mode,
                    "mode_label": labels[mode],
                    "mode_definition": description,
                    "tolerance_pct": tolerance_pct,
                    "coverage_threshold_pct": coverage_pct,
                    "target_market_count": len(current),
                    "minimum_common_markets": min_common,
                    "candidate_count": candidate_count,
                    "top_2": top,
                })
    payload = {
        "fixture": f"{HOME} - {AWAY}",
        "event_id": EVENT_ID,
        "actual_score": ACTUAL_SCORE,
        "minimum_odds_included": MIN_ODDS,
        "opening_target_markets": len(opening),
        "closing_target_markets": len(closing),
        "archive_index_stats": stats,
        "test_count": len(results),
        "score_definition": "Primary score match percentage = within-tolerance market matches / all usable target markets. Conditional match rate = within-tolerance matches / common markets and is reported separately, not used as the primary ranking metric.",
        "grid_definition": (
            "4 relative-tolerance modes x 5 tolerance levels x 5 coverage thresholds "
            "+ exact mode x 5 coverage thresholds = 105 distinct configurations. "
            "Coverage thresholds are 50, 60, 70, 80, and 90 percent. "
            "Exact mode has no tolerance dimension. Prices below 1.10 are excluded. "
            "All modes use archived consensus odds, not every individual bookmaker."
        ),
        "mode_definitions": labels,
        "results": results,
    }
    output = ROOT / "liverpool_score_grid_105_results.json"
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
