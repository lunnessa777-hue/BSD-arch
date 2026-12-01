"""Offline calibration diagnostics for pre-match lambda predictions."""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "reports" / "lambda_backtest" / "predictions.csv"
OUT = ROOT / "reports" / "lambda_backtest" / "calibration"
BIN_WIDTH = 0.5
MIN_N = 50


def _metrics(rows, prediction, actual, baseline):
    pred = [float(r[prediction]) for r in rows]
    obs = [float(r[actual]) for r in rows]
    base = [float(r[baseline]) for r in rows]
    errors = [p - a for p, a in zip(pred, obs)]
    base_errors = [p - a for p, a in zip(base, obs)]
    n = len(rows)
    return {
        "n": n,
        "lambda_mean": sum(pred) / n,
        "actual_mean": sum(obs) / n,
        "calibration_gap_actual_minus_lambda": sum(obs) / n - sum(pred) / n,
        "lambda_mae": sum(abs(x) for x in errors) / n,
        "lambda_rmse": math.sqrt(sum(x*x for x in errors) / n),
        "baseline_mean": sum(base) / n,
        "baseline_mae": sum(abs(x) for x in base_errors) / n,
        "baseline_rmse": math.sqrt(sum(x*x for x in base_errors) / n),
    }


def analyze(rows, min_n=MIN_N, bin_width=BIN_WIDTH):
    results = []
    for side, prediction, actual, baseline in (
        ("home", "home_lambda", "actual_home_goals", "home_baseline"),
        ("away", "away_lambda", "actual_away_goals", "away_baseline"),
    ):
        groups = defaultdict(list)
        for row in rows:
            value = float(row[prediction])
            lower = math.floor(value / bin_width) * bin_width
            groups[lower].append(row)
        for lower, group in sorted(groups.items()):
            if len(group) < min_n:
                continue
            upper = lower + bin_width
            results.append({
                "side": side,
                "bin": f"{lower:.1f}-{upper:.1f}",
                "lower": lower,
                "upper": upper,
                **_metrics(group, prediction, actual, baseline),
            })
    return results


def main():
    with INPUT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    results = analyze(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "calibration.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    fields = [
        "side", "bin", "n", "lambda_mean", "actual_mean",
        "calibration_gap_actual_minus_lambda", "lambda_mae", "lambda_rmse",
        "baseline_mean", "baseline_mae", "baseline_rmse",
    ]
    with (OUT / "calibration.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: row[k] for k in fields} for row in results)

    lines = [
        "# Lambda calibration by prediction band", "",
        "Offline descriptive diagnostics; no model parameters changed.",
        f"Prediction bands are {BIN_WIDTH:.1f} wide; only bands with at least {MIN_N} matches are shown.",
        "Positive calibration gap means observed goals exceeded mean lambda; negative means lambda was higher.",
        "",
        "| Side | Predicted λ band | n | Mean λ | Mean actual goals | Actual − λ | λ MAE | Baseline MAE |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in results:
        lines.append(
            f"| {row['side']} | {row['bin']} | {row['n']} | {row['lambda_mean']:.3f} | "
            f"{row['actual_mean']:.3f} | {row['calibration_gap_actual_minus_lambda']:+.3f} | "
            f"{row['lambda_mae']:.3f} | {row['baseline_mae']:.3f} |"
        )
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Calibration analysis complete: {len(results)} bands from {len(rows)} predictions.")


if __name__ == "__main__":
    main()
