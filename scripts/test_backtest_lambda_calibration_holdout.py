"""Synthetic tests for chronological lambda calibration holdout."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.backtest_lambda_calibration_holdout import evaluate


def main():
    rows = []
    for day in range(1, 11):
        for j in range(10):
            lam = 0.5 + day * 0.1 + j * 0.01
            rows.append({
                "event_id": f"{day}-{j}",
                "kickoff": f"2026-01-{day:02d}T12:00:00Z",
                "home_lambda": str(lam),
                "actual_home_goals": str(0.4 + 1.1 * lam),
                "home_baseline": str(lam + 0.3),
                "away_lambda": str(lam * 0.8),
                "actual_away_goals": str(0.2 + 1.2 * lam * 0.8),
                "away_baseline": str(lam * 0.8 + 0.2),
            })
    result = evaluate(rows, train_share=0.7)
    assert result["train_n"] == 70 and result["test_n"] == 30
    assert result["train_end"] < result["test_start"]
    for side in ("home", "away"):
        assert result["sides"][side]["calibration_slope"] > 0
        assert result["sides"][side]["raw_lambda"]["n"] == 30
        assert result["sides"][side]["linear_calibrated_lambda"]["n"] == 30
    print("Chronological calibration holdout tests passed.")


if __name__ == "__main__":
    main()
