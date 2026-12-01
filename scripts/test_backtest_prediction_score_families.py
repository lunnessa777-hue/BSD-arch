#!/usr/bin/env python3
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import datetime, timezone
from decimal import Decimal

from scripts.backtest_prediction_score_families import (
    compare_candidate, js_distance, market_family, rank_candidates,
)


def identity(market, outcome, line=""):
    import json
    return json.dumps([market, "full_time", line, outcome, ""], separators=(",", ":"))


def make_entry(event_id, date, score, prices, league="League X"):
    markets = {identity("1x2", outcome): Decimal(str(price)).quantize(Decimal("0.001"))
               for outcome, price in prices.items()}
    families = {}
    for key, price in markets.items():
        family, outcome = market_family(key)
        families.setdefault(family, {})[outcome] = price
    return {
        "entry": {"event_id": event_id, "date": date, "home_team": "A", "away_team": "B", "league": league},
        "date_dt": datetime.fromisoformat(date.replace("Z", "+00:00")),
        "home_score": int(score.split("-")[0]),
        "away_score": int(score.split("-")[1]),
        "markets": markets,
        "families": families,
        "league": league,
    }


def test_js_distance_properties():
    assert js_distance([0.5, 0.5], [0.5, 0.5]) == 0
    assert 0 < js_distance([0.9, 0.1], [0.1, 0.9]) <= 1
    assert math.isclose(js_distance([0.9, 0.1], [0.1, 0.9]),
                        js_distance([0.1, 0.9], [0.9, 0.1]))


def test_family_parsing():
    family, outcome = market_family(identity("1x2", "home"))
    assert family == ("1x2", "full_time", "")
    assert outcome == "home|"


def test_rank_is_independent_of_candidate_score():
    target = make_entry("target", "2026-03-01T18:00:00Z", "1-0",
                        {"home": "2.000", "draw": "3.000", "away": "4.000"})
    exact = make_entry("exact", "2026-02-01T18:00:00Z", "5-4",
                       {"home": "2.000", "draw": "3.000", "away": "4.000"})
    close = make_entry("close", "2026-02-02T18:00:00Z", "1-0",
                       {"home": "2.010", "draw": "3.010", "away": "4.010"})
    ranks1 = rank_candidates(target, [exact, close, target])
    exact["home_score"], exact["away_score"] = 0, 0
    ranks2 = rank_candidates(target, [exact, close, target])
    for method in ranks1:
        assert [x["event_id"] for x in ranks1[method]] == [x["event_id"] for x in ranks2[method]]
        assert ranks1[method][0]["event_id"] == "exact"


def test_coverage_and_tolerance_metrics_are_reported():
    target = make_entry("target", "2026-03-01T18:00:00Z", "1-0",
                        {"home": "2.000", "draw": "3.000", "away": "4.000"})
    candidate = make_entry("candidate", "2026-02-01T18:00:00Z", "0-0",
                           {"home": "2.010", "draw": "3.000", "away": "4.000"})
    row = compare_candidate(target, candidate)
    assert row is not None
    assert row["coverage_pct"] == 100
    assert row["common"] == 3
    assert row["mean_absolute_odds_difference"] > 0
    assert "match_pct_0068" in row and "match_pct_0070" in row
    assert row["family_js_distance"] >= 0


if __name__ == "__main__":
    test_js_distance_properties()
    test_family_parsing()
    test_rank_is_independent_of_candidate_score()
    test_coverage_and_tolerance_metrics_are_reported()
    print("Multi-league Tahmin Skor backtest tests passed.")
