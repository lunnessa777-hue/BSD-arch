"""Synthetic no-lookahead tests for the offline lambda backtest."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.backtest_pre_match_lambda import run_backtest


def event(eid, date, home, away, hg, ag, status="finished"):
    return {
        "id": eid, "event_date": date, "status": status,
        "home_team": home, "away_team": away,
        "home_score": hg, "away_score": ag,
    }


def main():
    rows = []
    # Five prior home games for H and five prior away games for A.
    for i, (hg, ag) in enumerate([(2, 0), (2, 1), (1, 0), (3, 1), (2, 2)], 1):
        rows.append(event(f"h{i}", f"2026-01-0{i}T12:00:00Z", "Home H", f"Opp H{i}", hg, ag))
    for i, (hg, ag) in enumerate([(1, 2), (0, 1), (2, 2), (1, 3), (0, 1)], 1):
        rows.append(event(f"a{i}", f"2026-01-0{i}T13:00:00Z", f"Opp A{i}", "Away A", hg, ag))
    # Target must use the above ten results; target result is appended only after prediction.
    rows.append(event("target", "2026-01-10T12:00:00Z", "Home H", "Away A", 3, 1))
    # A same-time fixture cannot leak into target's sample.
    rows.append(event("same-time", "2026-01-10T12:00:00Z", "Home H", "Same Time FC", 9, 0))
    # In-progress and future fixtures are never eligible training results.
    rows.append(event("live", "2026-01-09T12:00:00Z", "Home H", "Live FC", 8, 0, "in_progress"))
    predictions, summary = run_backtest(rows, last_n=5)
    target = next(row for row in predictions if row["event_id"] == "target")
    assert target["home_sample"] == 5 and target["away_sample"] == 5
    assert target["actual_home_goals"] == 3 and target["actual_away_goals"] == 1
    assert abs(target["home_lambda"] - 1.4) < 1e-9
    assert abs(target["away_lambda"] - 1.3) < 1e-9
    assert "same-time" not in {row["event_id"] for row in predictions}
    assert summary["scored_targets"] == 1
    print("Offline lambda walk-forward backtest tests passed; no API requests made.")


if __name__ == "__main__":
    main()
