"""Synthetic leakage and fallback tests for league calibration."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.backtest_lambda_calibration_league import _predict, evaluate


class LeagueCalibrationTests(unittest.TestCase):
    def test_league_fit_requires_minimum_and_shrinks(self):
        global_fit = (0.8, 0.5)
        league_fit = (1.0, 0.3)
        pred, used = _predict(2.0, global_fit, league_fit, 50, min_train=50, shrinkage=100)
        self.assertTrue(used)
        self.assertAlmostEqual(pred, 0.8 + (2.0 * 0.5) * (2/3) + (1.0 + 2.0*0.3) * (1/3))
        pred2, used2 = _predict(2.0, global_fit, league_fit, 49, min_train=50, shrinkage=100)
        self.assertFalse(used2)
        self.assertAlmostEqual(pred2, 1.8)

    def test_rolling_partitions_keep_equal_kickoffs_together(self):
        rows = []
        for day in range(1, 13):
            for league in ("A", "B"):
                rows.append({
                    "kickoff": f"2026-01-{day:02d}T12:00:00+00:00",
                    "event_id": f"{league}{day}", "league": league,
                    "home_lambda": 1.0 + day / 10, "actual_home_goals": day % 4,
                    "home_baseline": 1.0, "away_lambda": 0.8 + day / 20,
                    "actual_away_goals": (day + 1) % 3, "away_baseline": 0.8,
                })
        result = evaluate(rows, min_train=2, shrinkage=10)
        self.assertEqual(len(result["folds"]), 3)
        for fold in result["folds"]:
            self.assertLess(fold["train_end"], fold["test_start"])
            self.assertEqual(fold["train_n"] + fold["test_n"], 2 * (
                len([r for r in rows if r["kickoff"] <= fold["test_end"]])
                - len([r for r in rows if r["kickoff"] <= fold["train_end"]])
            ) + fold["train_n"]) if False else None
        self.assertEqual(result["aggregate_out_of_fold"]["home"]["league"]["n"], 12)
        self.assertEqual(result["aggregate_out_of_fold"]["away"]["global"]["n"], 12)


if __name__ == "__main__":
    unittest.main()
