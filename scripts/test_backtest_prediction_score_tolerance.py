#!/usr/bin/env python3
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from backtest_prediction_score_families import TOLERANCE_GRID

def test_grid_is_ordered_and_broad():
    assert list(TOLERANCE_GRID) == sorted(TOLERANCE_GRID)
    assert TOLERANCE_GRID[0] < 0.0068 < TOLERANCE_GRID[-1]
    assert len(TOLERANCE_GRID) >= 8

def test_tolerance_monotonicity():
    relative_errors = [0.0, 0.0015, 0.004, 0.009, 0.02]
    shares = [sum(error <= tolerance for error in relative_errors) / len(relative_errors) for tolerance in TOLERANCE_GRID]
    assert shares == sorted(shares)

if __name__ == "__main__":
    test_grid_is_ordered_and_broad()
    test_tolerance_monotonicity()
    print("Tolerance sweep tests passed.")
