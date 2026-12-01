#!/usr/bin/env python3
"""Independent chronological validation on the latest 200 archived fixtures.

Reuses the isolated archive-only score model, but selects a new recent window
and tunes hyperparameters by scoreline log-loss rather than exact-hit rate.
"""
from __future__ import annotations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import score_model_200 as model
from backtest_prediction_score_families import prepare_entries

MAX_TARGETS = 200
TEMPERATURES = (0.08, 0.12, 0.16, 0.24, 0.32, 0.48, 0.64)

# Keep this run isolated from the earlier model artifacts.
model.OUT = Path("score-model-independent-200-results")
model.TEMPERATURES = TEMPERATURES

def choose_by_logloss(train_rows):
    trials = []
    for k in model.NEIGHBOR_COUNTS:
        for temperature in TEMPERATURES:
            vals = []
            for row in train_rows:
                pred = model.predict_distribution(row["candidates"], k, temperature, weighted=True)
                if pred is not None:
                    vals.append(model.evaluate(pred, row["actual"]))
            if not vals:
                continue
            n = len(vals)
            trials.append({
                "k": k, "temperature": temperature, "n": n,
                "exact_hit_pct": round(100 * sum(v["exact_hit"] for v in vals) / n, 3),
                "top3_hit_pct": round(100 * sum(v["top3_hit"] for v in vals) / n, 3),
                "total_goal_abs_error": round(sum(v["total_goal_abs_error"] for v in vals) / n, 4),
                "scoreline_log_loss": round(sum(v["scoreline_log_loss"] for v in vals) / n, 4),
            })
    if not trials:
        return {"k": 50, "temperature": 0.24}, []
    best = min(trials, key=lambda x: (
        x["scoreline_log_loss"], x["total_goal_abs_error"],
        -x["top3_hit_pct"], -x["exact_hit_pct"], x["k"], x["temperature"]
    ))
    return {"k": best["k"], "temperature": best["temperature"]}, trials

# New target cohort: the latest 200 eligible scored fixtures, not the earlier
# evenly spaced archive-wide sample.
model.select_target_sample = lambda prepared: prepared[-MAX_TARGETS:]
model.choose_hyperparameters = choose_by_logloss

if __name__ == "__main__":
    model.main()
    summary_path = model.OUT / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["selection_rule"] = (
        "Independent cohort: latest 200 eligible scored fixtures in chronological order. "
        "First 70% calibrates K and temperature by scoreline log-loss; final 30% is untouched holdout."
    )
    summary["hyperparameter_objective"] = "Minimize mean scoreline log-loss on calibration targets; ties broken by total-goal MAE, top-3 hit rate, then exact-hit rate."
    summary["temperature_grid"] = list(TEMPERATURES)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path = model.OUT / "summary.md"
    md = md_path.read_text(encoding="utf-8")
    md += "\n## Independent validation protocol\n\n- Hedefler: arşivdeki en yeni 200 uygun maç.\n- Parametre seçimi: kalibrasyon bölümünde skor dağılımı log-loss minimizasyonu.\n- Sıcaklık taraması: " + ", ".join(map(str, TEMPERATURES)) + ".\n- Bu kohort önceki arşiv geneline yayılmış örneklemden ayrıdır; tarihsel aday maçlar yalnızca hedef maçtan önceki kayıtlardır.\n"
    md_path.write_text(md, encoding="utf-8")
    print("\nIndependent validation metadata updated.")
