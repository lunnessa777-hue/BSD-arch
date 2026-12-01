"""Strictly offline walk-forward backtest for the pre-match lambda estimator.

Uses only archived event snapshots. No BSD API access, no model/UI mutation.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app as backend  # noqa: E402

FINISHED = {
    "finished", "complete", "completed", "ended", "ft", "full_time",
    "after_extra_time", "after_penalties", "finished_after_extra_time",
    "finished_after_penalties",
}


def parse_dt(value: Any):
    if value is None:
        return None
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def merged_archive_events(data_root: Path) -> list[dict]:
    by_id: dict[str, dict] = {}
    for path in sorted(data_root.rglob("events.json.gz")):
        payload = backend.read_gzip_json(path)
        if not isinstance(payload, list):
            continue
        for event in payload:
            if not isinstance(event, dict):
                continue
            raw_id = backend.get_value(event, "id", "event_id")
            if raw_id is None:
                continue
            key = str(raw_id)
            old = by_id.get(key, {})
            by_id[key] = {**old, **{k: v for k, v in event.items() if v is not None}}
    return list(by_id.values())


def _int_score(value):
    try:
        number = int(value)
        return number if number >= 0 else None
    except (TypeError, ValueError):
        return None


def _mean(rows, field):
    return sum(row[field] for row in rows) / len(rows)


def _metric(rows, prediction_key, actual_key):
    errors = [row[prediction_key] - row[actual_key] for row in rows]
    if not errors:
        return {"n": 0, "mae": None, "rmse": None, "bias": None}
    return {
        "n": len(errors),
        "mae": sum(abs(e) for e in errors) / len(errors),
        "rmse": math.sqrt(sum(e * e for e in errors) / len(errors)),
        "bias": sum(errors) / len(errors),
    }


def run_backtest(events: list[dict], last_n: int = 5) -> tuple[list[dict], dict]:
    """Evaluate each fixture before adding its result to team history.

    Fixtures with identical kickoff timestamps are evaluated as one batch, so
    none can leak into another fixture's pre-match sample.
    """
    fixtures = []
    for event in events:
        if str(backend.get_value(event, "status", "event_status") or "").strip().lower() not in FINISHED:
            continue
        kickoff = parse_dt(backend.get_value(event, "event_date", "date", "kickoff_at"))
        if kickoff is None:
            continue
        home, away = backend.event_sides(event)
        if not home or not away:
            continue
        hg, ag = backend.score_pair(event, "ft")
        hg, ag = _int_score(hg), _int_score(ag)
        if hg is None or ag is None:
            continue
        fixtures.append({
            "event_id": str(backend.get_value(event, "id", "event_id")),
            "kickoff": kickoff,
            "date": kickoff.isoformat(),
            "home_team": home,
            "away_team": away,
            "league": backend.event_league_name(event) or "Unknown league",
            "home_key": backend.norm_name(home),
            "away_key": backend.norm_name(away),
            "home_goals": hg,
            "away_goals": ag,
        })
    fixtures.sort(key=lambda x: (x["kickoff"], x["event_id"]))

    home_history: dict[str, list[dict]] = defaultdict(list)
    away_history: dict[str, list[dict]] = defaultdict(list)
    predictions: list[dict] = []
    full_sample_targets = 0
    partial_sample_targets = 0

    i = 0
    while i < len(fixtures):
        j = i + 1
        while j < len(fixtures) and fixtures[j]["kickoff"] == fixtures[i]["kickoff"]:
            j += 1
        batch = fixtures[i:j]

        # Score the whole kickoff batch before appending any of its results.
        for fixture in batch:
            h_hist = home_history[fixture["home_key"]][-last_n:]
            a_hist = away_history[fixture["away_key"]][-last_n:]
            if not h_hist or not a_hist:
                continue
            partial_sample_targets += 1
            if len(h_hist) < last_n or len(a_hist) < last_n:
                continue
            full_sample_targets += 1

            home_scored = _mean(h_hist, "for")
            home_conceded = _mean(h_hist, "against")
            away_scored = _mean(a_hist, "for")
            away_conceded = _mean(a_hist, "against")
            predictions.append({
                "event_id": fixture["event_id"],
                "kickoff": fixture["date"],
                "home_team": fixture["home_team"],
                "away_team": fixture["away_team"],
                "league": fixture["league"],
                "actual_home_goals": fixture["home_goals"],
                "actual_away_goals": fixture["away_goals"],
                "home_lambda": (home_scored + away_conceded) / 2,
                "away_lambda": (away_scored + home_conceded) / 2,
                "home_baseline": home_scored,
                "away_baseline": away_scored,
                "home_sample": len(h_hist),
                "away_sample": len(a_hist),
            })

        for fixture in batch:
            home_history[fixture["home_key"]].append({
                "for": fixture["home_goals"], "against": fixture["away_goals"]
            })
            away_history[fixture["away_key"]].append({
                "for": fixture["away_goals"], "against": fixture["home_goals"]
            })
        i = j

    home_model = _metric(predictions, "home_lambda", "actual_home_goals")
    away_model = _metric(predictions, "away_lambda", "actual_away_goals")
    home_base = _metric(predictions, "home_baseline", "actual_home_goals")
    away_base = _metric(predictions, "away_baseline", "actual_away_goals")

    def improvement(model, baseline):
        if model["mae"] is None or not baseline["mae"]:
            return None
        return (baseline["mae"] - model["mae"]) / baseline["mae"] * 100

    summary = {
        "method": "walk-forward; strictly prior completed home/away venue-specific matches",
        "last_n": last_n,
        "finished_fixtures_with_valid_date_and_score": len(fixtures),
        "targets_with_at_least_one_prior_home_and_away_sample": partial_sample_targets,
        "targets_with_full_samples_on_both_sides": full_sample_targets,
        "scored_targets": len(predictions),
        "coverage_full_sample_pct": (len(predictions) / len(fixtures) * 100) if fixtures else 0,
        "home": {
            "lambda": home_model, "team_home_scoring_baseline": home_base,
            "mae_improvement_vs_baseline_pct": improvement(home_model, home_base),
        },
        "away": {
            "lambda": away_model, "team_away_scoring_baseline": away_base,
            "mae_improvement_vs_baseline_pct": improvement(away_model, away_base),
        },
    }
    return predictions, summary


def main():
    data_root = backend.DATA_ROOT
    events = merged_archive_events(data_root)
    predictions, summary = run_backtest(events, last_n=5)
    out = ROOT / "reports" / "lambda_backtest"
    out.mkdir(parents=True, exist_ok=True)

    csv_path = out / "predictions.csv"
    fields = [
        "event_id", "kickoff", "home_team", "away_team", "league",
        "actual_home_goals", "home_lambda", "home_baseline", "home_sample",
        "actual_away_goals", "away_lambda", "away_baseline", "away_sample",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(predictions)

    summary["unique_archive_events_after_merge"] = len(events)
    home_model = summary["home"]["lambda"]
    away_model = summary["away"]["lambda"]
    home_base = summary["home"]["team_home_scoring_baseline"]
    away_base = summary["away"]["team_away_scoring_baseline"]
    summary["data_root"] = str(data_root)
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    def fmt(metric):
        return "n/a" if metric["mae"] is None else (
            f'MAE {metric["mae"]:.3f}; RMSE {metric["rmse"]:.3f}; '
            f'bias {metric["bias"]:+.3f}; n={metric["n"]}'
        )

    report = [
        "# Pre-match λ walk-forward backtest",
        "",
        "**Offline only:** archived event snapshots; no BSD API calls.",
        "**Leakage control:** each kickoff batch is predicted before any result "
        "from that same kickoff is added to history.",
        "",
        f'- Finished fixtures with valid score/date: {summary["finished_fixtures_with_valid_date_and_score"]}',
        f'- Targets with full 5+5 venue-specific samples: {summary["scored_targets"]}',
        f'- Full-sample coverage: {summary["coverage_full_sample_pct"]:.1f}%',
        "",
        "## Home goals",
        f'- λ model: {fmt(home_model)}',
        f'- Baseline (home team last-five home scoring mean): {fmt(home_base)}',
        f'- MAE improvement vs baseline: {summary["home"]["mae_improvement_vs_baseline_pct"] if summary["home"]["mae_improvement_vs_baseline_pct"] is not None else "n/a"}%',
        "",
        "## Away goals",
        f'- λ model: {fmt(away_model)}',
        f'- Baseline (away team last-five away scoring mean): {fmt(away_base)}',
        f'- MAE improvement vs baseline: {summary["away"]["mae_improvement_vs_baseline_pct"] if summary["away"]["mae_improvement_vs_baseline_pct"] is not None else "n/a"}%',
        "",
        "## Interpretation",
        "Lower MAE/RMSE is better. Positive MAE improvement means λ beat the "
        "team-scoring-only baseline; negative means it did worse. Results are "
        "descriptive for the currently archived sample and do not establish "
        "future predictive performance.",
        "",
    ]
    (out / "report.md").write_text("\n".join(report), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Reports written to {out}")


if __name__ == "__main__":
    main()
