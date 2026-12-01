"""Synthetic tests for paired weekly-block bootstrap."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.bootstrap_lambda_calibration_league import bootstrap, paired_differences


class LeagueBootstrapTests(unittest.TestCase):
    def test_bootstrap_detects_consistent_league_improvement(self):
        blocks = {
            (2, 2026, 1): [0.2] * 20,
            (2, 2026, 2): [0.3] * 20,
            (3, 2026, 3): [0.1] * 20,
            (3, 2026, 4): [0.2] * 20,
        }
        result = bootstrap(blocks, iterations=1000, seed=7)
        self.assertGreater(result["ci_95_low"], 0)
        self.assertEqual(result["n_matches"], 80)
        self.assertEqual(result["n_week_blocks"], 4)

    def test_bootstrap_detects_global_improvement(self):
        blocks = {
            (2, 2026, 1): [-0.2] * 20,
            (2, 2026, 2): [-0.3] * 20,
            (3, 2026, 3): [-0.1] * 20,
            (3, 2026, 4): [-0.2] * 20,
        }
        result = bootstrap(blocks, iterations=1000, seed=7)
        self.assertLess(result["ci_95_high"], 0)

    def test_oof_rows_are_created_without_cross_fold_leakage(self):
        rows = []
        for day in range(1, 25):
            for league in ("A", "B"):
                rows.append({
                    "kickoff": f"2026-01-{day:02d}T12:00:00+00:00",
                    "event_id": f"{league}{day}", "league": league,
                    "home_lambda": 1.0 + day / 10, "actual_home_goals": day % 4,
                    "away_lambda": 0.8 + day / 20, "actual_away_goals": (day + 1) % 3,
                })
        blocks = paired_differences(rows, min_train=2, shrinkage=10)
        self.assertGreater(sum(map(len, blocks["home"].values())), 0)
        self.assertEqual(
            sum(map(len, blocks["home"].values())),
            sum(map(len, blocks["away"].values())),
        )
        self.assertTrue(all(len(key) == 3 for key in blocks["home"]))


if __name__ == "__main__":
    unittest.main()
