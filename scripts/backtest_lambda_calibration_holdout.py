"""Chronological holdout test of a simple linear lambda calibration; offline only."""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "reports" / "lambda_backtest" / "predictions.csv"
OUT = ROOT / "reports" / "lambda_backtest" / "calibration_holdout"
TRAIN_SHARE = 0.70


def _fit_linear(rows, prediction, actual):
    xs = [float(r[prediction]) for r in rows]
    ys = [float(r[actual]) for r in rows]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom if denom else 0.0
    intercept = my - slope * mx
    return intercept, slope


def _metrics(rows, prediction_values, actual_key, baseline_key):
    actual = [float(r[actual_key]) for r in rows]
    baseline = [float(r[baseline_key]) for r in rows]
    errors = [p - a for p, a in zip(prediction_values, actual)]
    base_errors = [p - a for p, a in zip(baseline, actual)]
    n = len(rows)
    return {
        "n": n,
        "mae": sum(abs(x) for x in errors) / n,
        "rmse": math.sqrt(sum(x*x for x in errors) / n),
        "bias": sum(errors) / n,
        "baseline_mae": sum(abs(x) for x in base_errors) / n,
        "baseline_rmse": math.sqrt(sum(x*x for x in base_errors) / n),
        "baseline_bias": sum(base_errors) / n,
    }


def evaluate(rows, train_share=TRAIN_SHARE):
    rows = sorted(rows, key=lambda r: (r["kickoff"], str(r.get("event_id", ""))))
    kickoffs = sorted({r["kickoff"] for r in rows})
    if len(kickoffs) < 2:
        raise ValueError("At least two distinct kickoff timestamps are required.")
    split_index = max(1, min(len(kickoffs) - 1, int(len(kickoffs) * train_share)))
    train_cutoff = kickoffs[split_index]
    train = [r for r in rows if r["kickoff"] < train_cutoff]
    test = [r for r in rows if r["kickoff"] >= train_cutoff]
    if not train or not test:
        raise ValueError("Chronological train/test split produced an empty partition.")

    result = {
        "train_n": len(train),
        "test_n": len(test),
        "train_start": min(r["kickoff"] for r in train),
        "train_end": max(r["kickoff"] for r in train),
        "test_start": min(r["kickoff"] for r in test),
        "test_end": max(r["kickoff"] for r in test),
        "split_rule": "70% earliest distinct kickoff timestamps for fitting; remaining 30% held out; identical kickoff timestamps stay together.",
        "sides": {},
    }
    for side, pred_key, actual_key, base_key in (
        ("home", "home_lambda", "actual_home_goals", "home_baseline"),
        ("away", "away_lambda", "actual_away_goals", "away_baseline"),
    ):
        intercept, slope = _fit_linear(train, pred_key, actual_key)
        raw = [float(r[pred_key]) for r in test]
        calibrated = [max(0.0, intercept + slope * x) for x in raw]
        result["sides"][side] = {
            "calibration_intercept": intercept,
            "calibration_slope": slope,
            "raw_lambda": _metrics(test, raw, actual_key, base_key),
            "linear_calibrated_lambda": _metrics(test, calibrated, actual_key, base_key),
            "calibration_clips_at_zero": True,
        }
    return result


def main():
    with INPUT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    result = evaluate(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Chronological holdout test: linear lambda calibration", "",
        "Offline experiment only. No live model or Streamlit logic was changed.",
        result["split_rule"],
        f"Training: {result['train_n']} matches ({result['train_start']} to {result['train_end']}).",
        f"Holdout: {result['test_n']} matches ({result['test_start']} to {result['test_end']}).",
        "",
        "| Side | Method | MAE | RMSE | Bias | Baseline MAE |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for side, metrics in result["sides"].items():
        lines.append(f"| {side} | Raw λ | {metrics['raw_lambda']['mae']:.3f} | {metrics['raw_lambda']['rmse']:.3f} | {metrics['raw_lambda']['bias']:+.3f} | {metrics['raw_lambda']['baseline_mae']:.3f} |")
        lines.append(f"| {side} | Linear calibrated λ | {metrics['linear_calibrated_lambda']['mae']:.3f} | {metrics['linear_calibrated_lambda']['rmse']:.3f} | {metrics['linear_calibrated_lambda']['bias']:+.3f} | {metrics['linear_calibrated_lambda']['baseline_mae']:.3f} |")
        lines.append(f"| {side} | Fit | intercept {metrics['calibration_intercept']:.4f}; slope {metrics['calibration_slope']:.4f} | | | |")
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Chronological lambda calibration holdout test complete.")


if __name__ == "__main__":
    main()
