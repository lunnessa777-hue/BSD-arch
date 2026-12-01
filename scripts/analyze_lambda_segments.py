"""Offline league and time-segment diagnostics for the archived lambda backtest."""
from __future__ import annotations
import csv, json, math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "reports" / "lambda_backtest" / "predictions.csv"
OUT = ROOT / "reports" / "lambda_backtest" / "segments"


def metric(rows, prediction, actual):
    errors = [float(r[prediction]) - float(r[actual]) for r in rows]
    if not errors:
        return {"n": 0, "mae": None, "rmse": None, "bias": None}
    return {"n": len(errors), "mae": sum(abs(x) for x in errors)/len(errors),
            "rmse": math.sqrt(sum(x*x for x in errors)/len(errors)),
            "bias": sum(errors)/len(errors)}


def summarize(rows, dimension, key, min_n=50):
    groups = defaultdict(list)
    for row in rows:
        value = row.get(key) or "Unknown"
        groups[value].append(row)
    result = []
    for value, group in sorted(groups.items()):
        if len(group) < min_n:
            continue
        result.append({
            "dimension": dimension, "segment": value, "n": len(group),
            "home_lambda": metric(group, "home_lambda", "actual_home_goals"),
            "home_baseline": metric(group, "home_baseline", "actual_home_goals"),
            "away_lambda": metric(group, "away_lambda", "actual_away_goals"),
            "away_baseline": metric(group, "away_baseline", "actual_away_goals"),
        })
    return result


def analyze(rows, min_n=50):
    for row in rows:
        date = (row.get("kickoff") or "")[:10]
        year, month = (date.split("-") + ["", ""])[:2]
        row["year"] = year or "Unknown"
        row["quarter"] = f"{year}-Q{((int(month)-1)//3)+1}" if year and month.isdigit() else "Unknown"
    return (summarize(rows, "league", "league", min_n) +
            summarize(rows, "year", "year", min_n) +
            summarize(rows, "quarter", "quarter", min_n))


def main():
    with INPUT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    results = analyze(rows, min_n=50)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "segments.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = ["dimension", "segment", "n", "home_lambda_mae", "home_baseline_mae",
              "home_lambda_rmse", "away_lambda_mae", "away_baseline_mae",
              "away_lambda_rmse", "home_lambda_bias", "away_lambda_bias"]
    with (OUT / "segments.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for x in results:
            w.writerow({"dimension":x["dimension"],"segment":x["segment"],"n":x["n"],
                "home_lambda_mae":x["home_lambda"]["mae"],"home_baseline_mae":x["home_baseline"]["mae"],
                "home_lambda_rmse":x["home_lambda"]["rmse"],"away_lambda_mae":x["away_lambda"]["mae"],
                "away_baseline_mae":x["away_baseline"]["mae"],"away_lambda_rmse":x["away_lambda"]["rmse"],
                "home_lambda_bias":x["home_lambda"]["bias"],"away_lambda_bias":x["away_lambda"]["bias"]})
    lines = ["# Lambda segment analysis", "", "Offline descriptive analysis; no model parameters changed.",
             "Only segments with at least 50 predictions are listed.", "",
             "| Dimension | Segment | n | Home λ MAE | Home baseline MAE | Away λ MAE | Away baseline MAE |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for x in results:
        lines.append(f'| {x["dimension"]} | {x["segment"]} | {x["n"]} | {x["home_lambda"]["mae"]:.3f} | {x["home_baseline"]["mae"]:.3f} | {x["away_lambda"]["mae"]:.3f} | {x["away_baseline"]["mae"]:.3f} |')
    (OUT / "report.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print(f"Segment analysis complete: {len(results)} segments from {len(rows)} predictions.")
if __name__ == "__main__":
    main()
