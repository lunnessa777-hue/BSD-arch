#!/usr/bin/env python3
from datetime import datetime, timezone
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.analyze_prediction_tolerance import (
    build_candidate_rows, odds_decimal, parse_dt, rank_continuous, rank_at_tolerance,
)

def test_odds_precision():
    assert odds_decimal("2.0014") == odds_decimal("2.001")
    assert odds_decimal("2.0016") == odds_decimal("2.002")
    assert odds_decimal("1.0") is None

def test_strict_pre_match_filter_and_deduplication():
    target = datetime(2026, 11, 30, 18, tzinfo=timezone.utc)
    ref = {"m1": odds_decimal("2.000"), "m2": odds_decimal("3.000")}
    def entry(eid, date, score, p1, p2):
        return {"event_id": eid, "date": date, "home_score": int(score[0]),
                "away_score": int(score[2]), "home_team": "A", "away_team": "B",
                "markets": {"m1": {"price": p1}, "m2": {"price": p2}}}
    history = [
        entry("old", "2026-11-20T18:00:00Z", "1-1", "2.000", "3.000"),
        entry("same", "2026-11-30T18:00:00Z", "2-2", "2.000", "3.000"),
        entry("future", "2026-12-01T18:00:00Z", "1-1", "2.000", "3.000"),
        entry("old", "2026-11-20T18:00:00Z", "1-1", "2.000", "3.000"),
    ]
    rows = build_candidate_rows(history, ref, "target", target)
    assert [x["event_id"] for x in rows] == ["old"]
    assert rows[0]["score"] == "1-1"
    assert rank_continuous(rows)[0]["mean_relative_error"] == 0

def test_continuous_distance_separates_inside_tolerance():
    target = datetime(2026, 11, 30, 18, tzinfo=timezone.utc)
    ref = {"m1": odds_decimal("2.000"), "m2": odds_decimal("3.000")}
    history = [
        {"event_id": "near", "date": "2026-11-20T18:00:00Z", "home_score": 1, "away_score": 1,
         "markets": {"m1": {"price": "2.001"}, "m2": {"price": "3.001"}}},
        {"event_id": "farther", "date": "2026-11-21T18:00:00Z", "home_score": 2, "away_score": 2,
         "markets": {"m1": {"price": "2.010"}, "m2": {"price": "3.010"}}},
    ]
    rows = build_candidate_rows(history, ref, "target", target)
    assert rank_continuous(rows)[0]["event_id"] == "near"
    # Both are within 0.68%; the continuous distance still distinguishes them.
    ranked = rank_at_tolerance(rows, 0.0068, len(ref), continuous_tiebreak=True)
    assert ranked[0]["event_id"] == "near"

if __name__ == "__main__":
    test_odds_precision()
    test_strict_pre_match_filter_and_deduplication()
    test_continuous_distance_separates_inside_tolerance()
    print("Prediction tolerance audit tests passed.")
