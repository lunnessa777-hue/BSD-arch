#!/usr/bin/env python3
"""Offline regression tests for the four market-similarity formulas."""
import math
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from prediction_similarity import compare_market_sets, jensen_shannon_distance, rank_key


def identity(market, outcome, period="full_time", line=""):
    import json
    return json.dumps([market, period, line, outcome, ""], separators=(",", ":"))


class SimilarityFormulaTests(unittest.TestCase):
    def test_raw_log_distance_is_symmetric(self):
        ref = {identity("1x2", "home"): 4.0}
        doubled = {identity("1x2", "home"): 8.0}
        halved = {identity("1x2", "home"): 2.0}
        a = compare_market_sets(ref, doubled)
        b = compare_market_sets(ref, halved)
        self.assertAlmostEqual(a["mean_log_error"], b["mean_log_error"], places=12)
        self.assertAlmostEqual(a["mean_log_error"], math.log(2.0), places=12)

    def test_family_relative_is_equal_weighted_by_family(self):
        ref = {
            identity("1x2", "home"): 2.0,
            identity("1x2", "draw"): 3.0,
            identity("totals", "over"): 2.0,
        }
        old = {
            identity("1x2", "home"): 4.0,
            identity("1x2", "draw"): 3.0,
            identity("totals", "over"): 2.0,
        }
        result = compare_market_sets(ref, old)
        expected = (math.log(2.0) / 2.0 + 0.0) / 2.0
        self.assertAlmostEqual(result["family_mean_log_error"], expected, places=12)

    def test_js_requires_complete_matching_outcome_set(self):
        ref = {
            identity("1x2", "home"): 2.0,
            identity("1x2", "draw"): 3.0,
            identity("1x2", "away"): 4.0,
        }
        incomplete = {
            identity("1x2", "home"): 2.0,
            identity("1x2", "draw"): 3.0,
        }
        result = compare_market_sets(ref, incomplete)
        self.assertTrue(math.isinf(result["family_js_distance"]))
        self.assertEqual(result["js_family_coverage"], 0.0)
        self.assertEqual(result["family_js_penalty_score"], 1.0)

    def test_identical_complete_distribution_has_zero_distance(self):
        ref = {
            identity("1x2", "home"): 2.0,
            identity("1x2", "draw"): 3.0,
            identity("1x2", "away"): 4.0,
        }
        result = compare_market_sets(ref, dict(ref))
        self.assertAlmostEqual(result["family_js_distance"], 0.0, places=12)
        self.assertAlmostEqual(result["family_js_penalty_score"], 0.0, places=12)

    def test_two_sided_market_and_family_coverage(self):
        ref = {
            identity("1x2", "home"): 2.0,
            identity("1x2", "draw"): 3.0,
            identity("1x2", "away"): 4.0,
            identity("totals", "over"): 2.0,
            identity("totals", "under"): 2.0,
        }
        candidate = {
            identity("1x2", "home"): 2.1,
            identity("1x2", "draw"): 3.1,
            identity("1x2", "away"): 4.1,
        }
        result = compare_market_sets(ref, candidate)
        self.assertEqual(result["common"], 3)
        self.assertAlmostEqual(result["coverage"], 3 / 5)
        self.assertAlmostEqual(result["candidate_coverage"], 1.0)
        self.assertEqual(result["family_count"], 2)
        self.assertEqual(result["candidate_family_count"], 1)
        self.assertAlmostEqual(result["family_coverage"], 0.5)
        self.assertAlmostEqual(result["candidate_family_coverage"], 1.0)
        self.assertEqual(result["js_eligible_families"], 2)
        self.assertEqual(result["js_comparable_families"], 1)
        self.assertAlmostEqual(result["js_family_coverage"], 0.5)
        self.assertEqual(result["candidate_js_eligible_families"], 1)
        self.assertAlmostEqual(result["candidate_js_family_coverage"], 1.0)

    def test_coverage_does_not_break_formula_distance_ties(self):
        lower_coverage = {
            "mean_log_error": 0.1, "family_mean_log_error": 0.2,
            "family_js_distance": 0.3, "family_js_penalty_score": 0.4,
            "coverage": 0.2, "family_coverage": 0.2,
            "js_family_coverage": 0.2, "exact": 1, "common": 2,
        }
        higher_coverage = {
            **lower_coverage, "coverage": 1.0,
            "family_coverage": 1.0, "js_family_coverage": 1.0,
            "exact": 9, "common": 20,
        }
        for method in ("raw_relative", "family_relative", "family_js"):
            self.assertEqual(
                rank_key(lower_coverage, method),
                rank_key(higher_coverage, method),
            )

    def test_js_is_bounded_and_symmetric(self):
        self.assertAlmostEqual(jensen_shannon_distance([0.8, 0.2], [0.2, 0.8]),
                               jensen_shannon_distance([0.2, 0.8], [0.8, 0.2]))
        self.assertGreaterEqual(jensen_shannon_distance([0.99, 0.01], [0.01, 0.99]), 0.0)
        self.assertLessEqual(jensen_shannon_distance([0.99, 0.01], [0.01, 0.99]), 1.0)


if __name__ == "__main__":
    unittest.main()
