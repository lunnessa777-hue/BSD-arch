"""Expanding-window rolling-origin test for linear lambda calibration; offline only."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.backtest_lambda_calibration_holdout import _fit_linear, _metrics

INPUT = ROOT / "reports" / "lambda_backtest" / "predictions.csv"
OUT = ROOT / "reports" / "lambda_backtest" / "calibration_rolling"


def evaluate(rows):
    rows = sorted(rows, key=lambda r: (r["kickoff"], str(r.get("event_id", ""))))
    dates = sorted({r["kickoff"] for r in rows})
    n_dates = len(dates)
    boundaries = [int(n_dates * 0.50), int(n_dates * (2/3)), int(n_dates * (5/6)), n_dates]
    boundaries = sorted(set(max(1, min(n_dates, x)) for x in boundaries))
    folds = []
    oof = {"home": [], "away": []}
    previous = int(n_dates * 0.50)
    for fold_no, end in enumerate(boundaries, start=1):
        if end <= previous:
            continue
        train_dates = set(dates[:previous])
        test_dates = set(dates[previous:end])
        train = [r for r in rows if r["kickoff"] in train_dates]
        test = [r for r in rows if r["kickoff"] in test_dates]
        fold = {
            "fold": fold_no,
            "train_n": len(train),
            "test_n": len(test),
            "train_end": max(r["kickoff"] for r in train),
            "test_start": min(r["kickoff"] for r in test),
            "test_end": max(r["kickoff"] for r in test),
            "sides": {},
        }
        for side, pred_key, actual_key, base_key in (
            ("home", "home_lambda", "actual_home_goals", "home_baseline"),
            ("away", "away_lambda", "actual_away_goals", "away_baseline"),
        ):
            intercept, slope = _fit_linear(train, pred_key, actual_key)
            raw = [float(r[pred_key]) for r in test]
            calibrated = [max(0.0, intercept + slope * x) for x in raw]
            fold["sides"][side] = {
                "intercept": intercept,
                "slope": slope,
                "raw": _metrics(test, raw, actual_key, base_key),
                "calibrated": _metrics(test, calibrated, actual_key, base_key),
            }
            for row, raw_value, cal_value in zip(test, raw, calibrated):
                oof[side].append({
                    "actual": float(row[actual_key]),
                    "raw": raw_value,
                    "calibrated": cal_value,
                    "baseline": float(row[base_key]),
                })
        folds.append(fold)
        previous = end

    aggregate = {}
    for side, values in oof.items():
        n = len(values)
        actual = [x["actual"] for x in values]
        aggregate[side] = {}
        for method in ("raw", "calibrated", "baseline"):
            errors = [x[method] - x["actual"] for x in values]
            aggregate[side][method] = {
                "n": n,
                "mae": sum(abs(x) for x in errors) / n,
                "rmse": (sum(x*x for x in errors) / n) ** 0.5,
                "bias": sum(errors) / n,
            }
    return {
        "folds": folds,
        "aggregate_out_of_fold": aggregate,
        "rule": "Expanding-window: fit on earliest 50%, then test consecutive later time blocks; refit only with data before each block; equal kickoff timestamps stay together.",
    }


def main():
    with INPUT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    result = evaluate(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Expanding-window rolling-origin lambda calibration", "",
        "Offline experiment only; no production lambda logic changed.",
        result["rule"], "",
        "| Fold | Train n | Test n | Test start | Test end | Home raw MAE | Home calibrated MAE | Away raw MAE | Away calibrated MAE |",
        "|---:|---:|---:|---|---|---:|---:|---:|---:|",
    ]
    for f in result["folds"]:
        h, a = f["sides"]["home"], f["sides"]["away"]
        lines.append(
            f"| {f['fold']} | {f['train_n']} | {f['test_n']} | {f['test_start']} | {f['test_end']} | "
            f"{h['raw']['mae']:.3f} | {h['calibrated']['mae']:.3f} | "
            f"{a['raw']['mae']:.3f} | {a['calibrated']['mae']:.3f} |"
        )
    lines += ["", "## Aggregate out-of-fold metrics", "",
              "| Side | Method | n | MAE | RMSE | Bias |", "|---|---|---:|---:|---:|---:|"]
    for side, methods in result["aggregate_out_of_fold"].items():
        for method, m in methods.items():
            lines.append(f"| {side} | {method} | {m['n']} | {m['mae']:.3f} | {m['rmse']:.3f} | {m['bias']:+.3f} |")
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Rolling-origin calibration complete: {len(result['folds'])} folds.")


if __name__ == "__main__":
    main()
