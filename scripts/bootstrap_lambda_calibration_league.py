"""Paired weekly-block bootstrap for global vs league-shrunk lambda calibration."""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.backtest_lambda_calibration_league import _fit, _predict

INPUT = ROOT / "reports" / "lambda_backtest" / "predictions.csv"
OUT = ROOT / "reports" / "lambda_backtest" / "calibration_league_bootstrap"


def _quantile(values, q):
    ordered = sorted(values)
    if not ordered:
        return None
    pos = (len(ordered) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] * (1 - frac) + ordered[hi] * frac


def paired_differences(rows, min_train=50, shrinkage=100):
    rows = sorted(rows, key=lambda r: (r["kickoff"], str(r.get("event_id", ""))))
    dates = sorted({r["kickoff"] for r in rows})
    if len(dates) < 4:
        raise ValueError("At least four distinct kickoff timestamps are required.")
    boundaries = sorted(set(max(1, min(len(dates), int(len(dates) * x)))
                             for x in (0.50, 2 / 3, 5 / 6, 1.0)))
    previous = max(1, int(len(dates) * 0.50))
    sides = {
        "home": ("home_lambda", "actual_home_goals"),
        "away": ("away_lambda", "actual_away_goals"),
    }
    blocks = {side: defaultdict(list) for side in sides}
    for fold_no, end in enumerate(boundaries, start=1):
        if end <= previous:
            continue
        train_dates, test_dates = set(dates[:previous]), set(dates[previous:end])
        train = [r for r in rows if r["kickoff"] in train_dates]
        test = [r for r in rows if r["kickoff"] in test_dates]
        league_train = defaultdict(list)
        for row in train:
            league_train[row.get("league") or "Unknown"].append(row)
        for side, (x_key, y_key) in sides.items():
            global_fit = _fit(train, x_key, y_key)
            for row in test:
                raw, actual = float(row[x_key]), float(row[y_key])
                group = league_train.get(row.get("league") or "Unknown", [])
                league_fit = _fit(group, x_key, y_key) if len(group) >= min_train else None
                league_pred, _ = _predict(raw, global_fit, league_fit, len(group),
                                          min_train=min_train, shrinkage=shrinkage)
                global_pred = max(0.0, global_fit[0] + global_fit[1] * raw)
                # Positive delta means the league-shrunk model has lower absolute error.
                delta = abs(global_pred - actual) - abs(league_pred - actual)
                dt = datetime.fromisoformat(row["kickoff"])
                iso = dt.isocalendar()
                block_key = (fold_no, iso.year, iso.week)
                blocks[side][block_key].append(delta)
        previous = end
    return blocks


def bootstrap(blocks, iterations=10000, seed=20261201):
    rng = random.Random(seed)
    fold_blocks = defaultdict(list)
    for key, values in blocks.items():
        fold_blocks[key[0]].append(values)
    if not fold_blocks or any(not group for group in fold_blocks.values()):
        raise ValueError("No out-of-fold weekly blocks available.")
    observed_values = [v for values in blocks.values() for v in values]
    observed = sum(observed_values) / len(observed_values)
    estimates = []
    for _ in range(iterations):
        sampled = []
        for fold in sorted(fold_blocks):
            candidates = fold_blocks[fold]
            for _ in range(len(candidates)):
                sampled.extend(rng.choice(candidates))
        estimates.append(sum(sampled) / len(sampled))
    low, high = _quantile(estimates, 0.025), _quantile(estimates, 0.975)
    return {
        "n_matches": len(observed_values),
        "n_week_blocks": len(blocks),
        "observed_mae_delta_global_minus_league": observed,
        "ci_95_low": low,
        "ci_95_high": high,
        "bootstrap_probability_league_better": sum(x > 0 for x in estimates) / iterations,
        "iterations": iterations,
        "seed": seed,
        "interpretation": (
            "Positive delta favors league-shrunk calibration; negative delta favors global calibration. "
            "The 95% interval is a paired, fold-stratified weekly-block bootstrap interval."
        ),
    }


def analyze(rows, iterations=10000, seed=20261201):
    blocks = paired_differences(rows)
    return {side: bootstrap(side_blocks, iterations, seed)
            for side, side_blocks in blocks.items()}


def main():
    with INPUT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    result = analyze(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Paired weekly-block bootstrap: global vs league-shrunk lambda calibration",
        "",
        "Offline diagnostic only; no production model or score table is changed.",
        "Positive MAE delta means league-shrunk calibration is better.",
        "",
        "| Side | Matches | Weekly blocks | MAE delta (global − league) | 95% block-bootstrap CI | P(league better) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for side, item in result.items():
        lines.append(
            f"| {side} | {item['n_matches']} | {item['n_week_blocks']} | "
            f"{item['observed_mae_delta_global_minus_league']:+.5f} | "
            f"[{item['ci_95_low']:+.5f}, {item['ci_95_high']:+.5f}] | "
            f"{item['bootstrap_probability_league_better']:.3f} |"
        )
    lines += [
        "",
        "## Decision rule",
        "",
        "Treat league-specific calibration as supported only if the 95% interval is entirely above zero "
        "and the effect is practically meaningful. An interval crossing zero is inconclusive, not proof "
        "that the methods are identical.",
        "",
        "Bootstrap resampling is paired by match, uses seven-day calendar blocks, and is stratified by "
        "the three chronological test folds. The model fits are recalculated using only each fold's earlier "
        "training data; the bootstrap does not refit coefficients.",
    ]
    (OUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Paired weekly-block bootstrap complete (10,000 replicates per side).")


if __name__ == "__main__":
    main()
