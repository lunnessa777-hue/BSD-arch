"""Offline rolling-origin test of league-specific lambda calibration with shrinkage."""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.backtest_lambda_calibration_holdout import _fit_linear

INPUT = ROOT / "reports" / "lambda_backtest" / "predictions.csv"
OUT = ROOT / "reports" / "lambda_backtest" / "calibration_league"


def _fit(rows, x_key, y_key):
    if not rows:
        return 0.0, 1.0
    return _fit_linear(rows, x_key, y_key)


def _predict(raw, global_fit, league_fit=None, league_n=0, min_train=50, shrinkage=100):
    gi, gs = global_fit
    if league_fit is None or league_n < min_train:
        return max(0.0, gi + gs * raw), False
    li, ls = league_fit
    weight = league_n / (league_n + shrinkage)
    intercept = (1.0 - weight) * gi + weight * li
    slope = (1.0 - weight) * gs + weight * ls
    return max(0.0, intercept + slope * raw), True


def _metrics(pairs):
    errors = [pred - actual for pred, actual in pairs]
    n = len(errors)
    return {
        "n": n,
        "mae": sum(abs(e) for e in errors) / n if n else None,
        "rmse": math.sqrt(sum(e * e for e in errors) / n) if n else None,
        "bias": sum(errors) / n if n else None,
    }


def evaluate(rows, min_train=50, shrinkage=100):
    rows = sorted(rows, key=lambda r: (r["kickoff"], str(r.get("event_id", ""))))
    dates = sorted({r["kickoff"] for r in rows})
    if len(dates) < 4:
        raise ValueError("At least four distinct kickoff timestamps are required.")
    boundaries = sorted(set(max(1, min(len(dates), int(len(dates) * x)))
                             for x in (0.50, 2 / 3, 5 / 6, 1.0)))
    previous = max(1, int(len(dates) * 0.50))
    sides = {
        "home": ("home_lambda", "actual_home_goals", "home_baseline"),
        "away": ("away_lambda", "actual_away_goals", "away_baseline"),
    }
    collected = {s: {m: [] for m in ("raw", "global", "league", "baseline")}
                 for s in sides}
    folds = []
    for fold_no, end in enumerate(boundaries, start=1):
        if end <= previous:
            continue
        train_dates, test_dates = set(dates[:previous]), set(dates[previous:end])
        train = [r for r in rows if r["kickoff"] in train_dates]
        test = [r for r in rows if r["kickoff"] in test_dates]
        fold = {"fold": fold_no, "train_n": len(train), "test_n": len(test),
                "train_end": max(r["kickoff"] for r in train),
                "test_start": min(r["kickoff"] for r in test),
                "test_end": max(r["kickoff"] for r in test), "sides": {}}
        league_train = defaultdict(list)
        for row in train:
            league_train[row.get("league") or "Unknown"].append(row)
        for side, (x_key, y_key, base_key) in sides.items():
            global_fit = _fit(train, x_key, y_key)
            pairs = {m: [] for m in ("raw", "global", "league", "baseline")}
            eligible_test_n = 0
            eligible_leagues = set()
            for row in test:
                raw, actual = float(row[x_key]), float(row[y_key])
                global_pred = max(0.0, global_fit[0] + global_fit[1] * raw)
                group = league_train.get(row.get("league") or "Unknown", [])
                league_fit = _fit(group, x_key, y_key) if len(group) >= min_train else None
                league_pred, used = _predict(raw, global_fit, league_fit, len(group),
                                             min_train=min_train, shrinkage=shrinkage)
                if used:
                    eligible_test_n += 1
                    eligible_leagues.add(row.get("league") or "Unknown")
                values = {"raw": raw, "global": global_pred, "league": league_pred,
                          "baseline": float(row[base_key])}
                for method, prediction in values.items():
                    pairs[method].append((prediction, actual))
                    collected[side][method].append((prediction, actual))
            fold["sides"][side] = {
                "eligible_league_test_n": eligible_test_n,
                "eligible_league_count": len(eligible_leagues),
                "metrics": {m: _metrics(v) for m, v in pairs.items()},
            }
        folds.append(fold)
        previous = end
    return {
        "folds": folds,
        "aggregate_out_of_fold": {
            side: {method: _metrics(values) for method, values in methods.items()}
            for side, methods in collected.items()
        },
        "settings": {"min_league_train_n": min_train, "shrinkage_strength": shrinkage,
                     "rule": "League coefficients are fit only on earlier matches in the same league, blended with global coefficients using n/(n+shrinkage); otherwise global calibration is used. Equal kickoff timestamps remain in one partition."},
    }


def main():
    with INPUT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    result = evaluate(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# League-specific lambda calibration with shrinkage", "",
             "Offline rolling-origin experiment only; production logic is unchanged.",
             f"Minimum league training sample: {result['settings']['min_league_train_n']}; "
             f"shrinkage strength: {result['settings']['shrinkage_strength']}.",
             result["settings"]["rule"], "",
             "| Side | Method | n | MAE | RMSE | Bias |",
             "|---|---|---:|---:|---:|---:|"]
    for side, methods in result["aggregate_out_of_fold"].items():
        for method, metric in methods.items():
            lines.append(f"| {side} | {method} | {metric['n']} | {metric['mae']:.3f} | "
                         f"{metric['rmse']:.3f} | {metric['bias']:+.3f} |")
    lines += ["", "## Per-fold eligible league coverage", "",
              "| Fold | Side | Test n | Test matches with league fit | Eligible leagues |",
              "|---:|---|---:|---:|---:|"]
    for fold in result["folds"]:
        for side, metrics in fold["sides"].items():
            lines.append(f"| {fold['fold']} | {side} | {metrics['metrics']['league']['n']} | "
                         f"{metrics['eligible_league_test_n']} | {metrics['eligible_league_count']} |")
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"League calibration experiment complete: {len(result['folds'])} folds.")


if __name__ == "__main__":
    main()
