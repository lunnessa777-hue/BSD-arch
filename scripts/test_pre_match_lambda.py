"""Offline regression tests for archive-only, all-venue pre-match expected-goals estimates."""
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

            events = []
            # Alpha's latest five matches across both venues:
            # team goals [2,1,3,2,4], opponent goals [0,1,1,2,0].
            alpha = [
                ("home", 2, 0), ("away", 1, 1), ("home", 3, 1),
                ("away", 2, 2), ("home", 4, 0),
            ]
            for index, (venue, scored, conceded) in enumerate(alpha, start=1):
                is_home = venue == "home"
                events.append({
                    "id": f"a{index}", "event_date": f"2026-11-{index:02d}T15:00:00+00:00",
                    "status": "finished",
                    "home_team": "Alpha FC" if is_home else f"Alpha Opponent {index}",
                    "away_team": f"Alpha Opponent {index}" if is_home else "Alpha FC",
                    "home_score": scored if is_home else conceded,
                    "away_score": conceded if is_home else scored,
                })

            # Beta's latest five matches across both venues:
            # team goals [1,2,0,1,3], opponent goals [1,2,2,0,1].
            beta = [
                ("away", 1, 1), ("home", 2, 2), ("away", 0, 2),
                ("home", 1, 0), ("away", 3, 1),
            ]
            for index, (venue, scored, conceded) in enumerate(beta, start=1):
                is_home = venue == "home"
                events.append({
                    "id": f"b{index}", "event_date": f"2026-11-{index:02d}T18:00:00+00:00",
                    "status": "finished",
                    "home_team": f"Beta Opponent {index}" if not is_home else "Beta FC",
                    "away_team": "Beta FC" if not is_home else f"Beta Opponent {index}",
                    "home_score": conceded if not is_home else scored,
                    "away_score": scored if not is_home else conceded,
                })

            # Duplicate snapshot should be merged and counted once.
            events.append({
                "id": "a1", "event_date": "2026-11-01T15:00:00+00:00",
                "status": "finished", "home_team": "Alpha FC",
                "away_team": "Alpha Opponent 1",
            })
            events.extend([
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
            write_events(root / "2026-11" / "events.json.gz", events)

            result = backend.pre_match_expected_goals(
                "Alpha FC", "Beta FC", "2026-12-01T12:00:00+00:00", last_n=5
            )
            assert result["home_sample"] == 5, result
            assert result["away_sample"] == 5, result
            # Alpha scored 12/5, conceded 4/5; Beta scored 7/5, conceded 6/5.
            assert abs(result["home_lambda"] - 1.8) < 1e-9, result
            assert abs(result["away_lambda"] - 1.1) < 1e-9, result
            assert {m["venue"] for m in result["home_matches"]} == {"İç saha", "Deplasman"}
            assert {m["venue"] for m in result["away_matches"]} == {"İç saha", "Deplasman"}
            assert "same-day" not in {m["event_id"] for m in result["home_matches"]}
            assert "future" not in {m["event_id"] for m in result["away_matches"]}
            assert "live" not in {m["event_id"] for m in result["home_matches"]}
            assert sum(m["event_id"] == "a1" for m in result["home_matches"]) == 1

            # Missing history must remain missing rather than being filled with zero goals.
            insufficient = backend.pre_match_expected_goals(
                "No History FC", "Beta FC", "2026-12-01T12:00:00+00:00", last_n=5
            )
            assert insufficient["home_lambda"] is None
            assert insufficient["away_lambda"] is None
            assert insufficient["home_sample"] == 0
            print("All-venue pre-match lambda regression checks passed; no API requests made.")
    finally:
        backend.DATA_ROOT = original_root


if __name__ == "__main__":
    main()
