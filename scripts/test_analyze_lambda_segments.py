"Synthetic tests for league/time segmentation."
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.analyze_lambda_segments import analyze

def main():
    rows = []
    for i in range(60):
        rows.append({
            "kickoff": f"2026-0{(i % 3) + 1}-10T12:00:00Z",
            "league": "League A",
            "home_lambda": "1.0", "actual_home_goals": "1", "home_baseline": "1.5",
            "away_lambda": "0.8", "actual_away_goals": "1", "away_baseline": "1.2",
        })
    result = analyze(rows, min_n=50)
    assert any(x["dimension"] == "league" and x["segment"] == "League A" and x["n"] == 60 for x in result)
    assert any(x["dimension"] == "year" and x["segment"] == "2026" for x in result)
    assert any(x["dimension"] == "quarter" and x["segment"] == "2026-Q1" for x in result)
    print("Offline league/time segmentation tests passed.")

if __name__ == "__main__":
    main()
