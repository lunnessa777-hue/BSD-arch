#!/usr/bin/env python3
"""Run the 5x5 tolerance/reference grid for Liverpool-Manchester United."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app as backend  # noqa: E402

EVENT_ID = "209641"
HOME = "Liverpool"
AWAY = "Manchester United"
ACTUAL_SCORE = "4-0"


def score_text(entry):
    try:
        return f"{int(float(entry.get('home_score')))}-{int(float(entry.get('away_score')))}"
    except (TypeError, ValueError):
        return "?"


def main():
    current = backend.get_archived_market_odds(EVENT_ID, "historical")
    if not current:
        raise SystemExit(f"No opening consensus markets found for event {EVENT_ID}")

    history, stats = backend.historical_market_index()
    total_reference_markets = len(current)
    results = []

    for tolerance_pct in range(1, 6):
        for reference_pct in range(1, 6):
            min_common = max(1, math.ceil(total_reference_markets * reference_pct / 100.0))
            candidates = []
            for entry in history:
                if str(entry.get("event_id")) == EVENT_ID:
                    continue
                if entry.get("home_score") is None or entry.get("away_score") is None:
                    continue

                common = exact = within = 0
                old = entry["markets"]
                for identity, current_item in current.items():
                    previous = old.get(identity)
                    if previous is None:
                        continue
                    try:
                        ref_price = float(current_item["price"])
                        old_price = float(previous["price"])
                    except (TypeError, ValueError, KeyError):
                        continue
                    if ref_price <= 0:
                        continue
                    common += 1
                    if abs(old_price - ref_price) < 1e-12:
                        exact += 1
                    if abs(old_price / ref_price - 1.0) <= tolerance_pct / 100.0:
                        within += 1

                if common < min_common:
                    continue

                candidates.append({
                    "match_pct": within / common * 100.0,
                    "exact": exact,
                    "within": within,
                    "common": common,
                    "coverage_pct": common / total_reference_markets * 100.0,
                    "entry": entry,
                })

            candidates.sort(
                key=lambda c: (
                    c["match_pct"], c["within"], c["exact"],
                    c["coverage_pct"], str(c["entry"].get("date") or ""),
                ),
                reverse=True,
            )

            top = []
            for rank, candidate in enumerate(candidates[:2], start=1):
                entry = candidate["entry"]
                top.append({
                    "rank": rank,
                    "predicted_score": score_text(entry),
                    "match_pct": round(candidate["match_pct"], 3),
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

            results.append({
                "tolerance_pct": tolerance_pct,
                "reference_pct": reference_pct,
                "minimum_common_markets": min_common,
                "candidate_count": len(candidates),
                "top_2": top,
            })

    payload = {
        "fixture": f"{HOME} - {AWAY}",
        "event_id": EVENT_ID,
        "actual_score": ACTUAL_SCORE,
        "target_opening_market_count": total_reference_markets,
        "archive_index_stats": stats,
        "method": {
            "tolerance": "relative odds difference: abs(historical/current - 1) <= tolerance_pct/100",
            "reference": "minimum shared-market coverage: common_markets / target_markets >= reference_pct/100; at least one common market",
            "ranking": "match percentage, within-tolerance count, exact odds count, coverage, newest date",
            "note": "Isolated 5x5 diagnostic; production app code is unchanged.",
        },
        "grid": results,
    }

    out = ROOT / "liverpool_score_grid_results.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"\nSaved: {out}")


if __name__ == "__main__":
    main()
