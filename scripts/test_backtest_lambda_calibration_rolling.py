"""Synthetic tests for expanding-window calibration evaluation."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.backtest_lambda_calibration_rolling import evaluate


def main():
    rows = []
    for day in range(1, 13):
        for j in range(4):
            lam = 0.6 + day * 0.08 + j * 0.01
            rows.append({
                "event_id": f"{day}-{j}",
                "kickoff": f"2026-01-{day:02d}T12:00:00Z",
                "home_lambda": str(lam),
                "actual_home_goals": str(0.5 + 1.05 * lam),
                "home_baseline": str(lam + 0.2),
                "away_lambda": str(lam * 0.9),
                "actual_away_goals": str(0.3 + 1.1 * lam * 0.9),
                "away_baseline": str(lam * 0.9 + 0.2),
            })
    result = evaluate(rows)
    assert len(result["folds"]) == 3
    for fold in result["folds"]:
        assert fold["train_end"] < fold["test_start"]
        assert fold["train_n"] > 0 and fold["test_n"] > 0
    assert result["aggregate_out_of_fold"]["home"]["raw"]["n"] == 24
    assert result["aggregate_out_of_fold"]["away"]["calibrated"]["n"] == 24
    print("Expanding-window calibration tests passed.")


if __name__ == "__main__":
    main()
