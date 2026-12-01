"""Synthetic tests for offline lambda calibration diagnostics."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.analyze_lambda_calibration import analyze


def main():
    rows = []
    for i in range(60):
        rows.append({
            "home_lambda": "1.2", "actual_home_goals": "1",
            "home_baseline": "1.5",
            "away_lambda": "0.7", "actual_away_goals": "1",
            "away_baseline": "1.1",
        })
    result = analyze(rows, min_n=50, bin_width=0.5)
    home = next(x for x in result if x["side"] == "home")
    away = next(x for x in result if x["side"] == "away")
    assert home["n"] == 60 and home["bin"] == "1.0-1.5"
    assert abs(home["lambda_mean"] - 1.2) < 1e-9
    assert abs(home["actual_mean"] - 1.0) < 1e-9
    assert abs(home["calibration_gap_actual_minus_lambda"] + 0.2) < 1e-9
    assert away["n"] == 60 and away["bin"] == "0.5-1.0"
    assert abs(away["lambda_mae"] - 0.3) < 1e-9
    assert not any(x["side"] == "home" and x["bin"] == "1.5-2.0" for x in result)
    print("Offline lambda calibration tests passed.")


if __name__ == "__main__":
    main()
