"""Offline regression tests for archive-only pre-match expected-goals estimates."""
import gzip
import json
import tempfile
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as backend


def write_events(path: Path, events: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(events, handle)


def main() -> None:
    original_root = backend.DATA_ROOT
    try:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            backend.DATA_ROOT = root

            alpha_events = []
            beta_events = []
            # Alpha's five latest home fixtures: scored [2,3,1,2,4], conceded [0,1,1,2,0].
            alpha_scores = [(2, 0), (3, 1), (1, 1), (2, 2), (4, 0)]
            for index, (home_goals, away_goals) in enumerate(alpha_scores, start=1):
                alpha_events.append({
                    "id": f"a{index}", "event_date": f"2026-11-0{index}T15:00:00+00:00",
                    "status": "finished", "home_team": "Alpha FC", "away_team": f"Opponent {index}",
                    "home_score": home_goals, "away_score": away_goals,
                })

            # Beta's five latest away fixtures: scored [1,2,2,0,1], conceded [1,2,0,1,3].
            beta_scores = [(1, 1), (2, 2), (0, 2), (1, 0), (3, 1)]
            for index, (opponent_goals, beta_goals) in enumerate(beta_scores, start=1):
                beta_events.append({
                    "id": f"b{index}", "event_date": f"2026-11-0{index}T18:00:00+00:00",
                    "status": "finished", "home_team": f"Beta Opponent {index}", "away_team": "Beta FC",
                    "home_score": opponent_goals, "away_score": beta_goals,
                })

            # Duplicate snapshot: detail score must merge with the earlier summary.
            duplicate_summary = {
                "id": "a1", "event_date": "2026-11-01T15:00:00+00:00",
                "status": "finished", "home_team": "Alpha FC", "away_team": "Opponent 1",
            }
            write_events(root / "2026-11" / "events.json.gz", alpha_events + beta_events + [
                duplicate_summary,
                {"id": "same-day", "event_date": "2026-12-01T13:00:00+00:00",
                 "status": "finished", "home_team": "Alpha FC", "away_team": "Same Day",
                 "home_score": 9, "away_score": 0},
                {"id": "future", "event_date": "2026-12-02T10:00:00+00:00",
                 "status": "finished", "home_team": "Future Opponent", "away_team": "Beta FC",
                 "home_score": 0, "away_score": 9},
                {"id": "live", "event_date": "2026-11-30T10:00:00+00:00",
                 "status": "in_progress", "home_team": "Alpha FC", "away_team": "Live Opponent",
                 "home_score": 8, "away_score": 0},
            ])
            write_events(root / "2026-11-duplicate" / "events.json.gz", [
                {"id": "a1", "event_date": "2026-11-01T15:00:00+00:00",
                 "status": "finished", "home_team": "Alpha FC", "away_team": "Opponent 1",
                 "home_score": 2, "away_score": 0},
            ])

            result = backend.pre_match_expected_goals(
                "Alpha FC", "Beta FC", "2026-12-01T12:00:00+00:00", last_n=5
            )
            assert result["home_sample"] == 5, result
            assert result["away_sample"] == 5, result
            assert abs(result["home_lambda"] - 1.9) < 1e-9, result
            assert abs(result["away_lambda"] - 1.0) < 1e-9, result
            assert "same-day" not in {m["event_id"] for m in result["home_matches"]}
            assert "future" not in {m["event_id"] for m in result["away_matches"]}
            assert "live" not in {m["event_id"] for m in result["home_matches"]}
            assert sum(m["event_id"] == "a1" for m in result["home_matches"]) == 1

            # Missing history must stay missing; it must never be filled with zero goals.
            insufficient = backend.pre_match_expected_goals(
                "No History FC", "Beta FC", "2026-12-01T12:00:00+00:00", last_n=5
            )
            assert insufficient["home_lambda"] is None
            assert insufficient["away_lambda"] is None
            assert insufficient["home_sample"] == 0
            print("Pre-match lambda regression checks passed; no API requests made.")
    finally:
        backend.DATA_ROOT = original_root


if __name__ == "__main__":
    main()
