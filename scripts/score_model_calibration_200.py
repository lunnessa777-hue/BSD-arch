#!/usr/bin/env python3
"""Offline walk-forward scoreline model using archived odds only.

At most 200 target fixtures are sampled. Earlier completed matches are used as
the historical analogue pool; no BSD API calls are made. Candidate ranking
uses odds only; scores are used only to fit/evaluate the scoreline distribution.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

os.environ["BACKTEST_MAX_TARGETS"] = "200"
os.environ["BSD_API_KEY"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app as backend
from backtest_prediction_score_families import (
    prepare_entries, select_target_sample, rank_candidates,
)

MAX_TARGETS = 200
TRAIN_FRACTION = 0.70
NEIGHBOR_COUNTS = (20, 50, 100)
TEMPERATURES = (0.08, 0.12, 0.16, 0.24, 0.32, 0.50, 0.80, 1.00)
COVERAGE_PENALTY = 0.03
OUT = Path("score-model-calibration-results")


def effective_distance(row):
    # Small penalty for incomplete market coverage; no score information.
    return float(row["mean_relative_error"]) + COVERAGE_PENALTY * (1.0 - float(row["coverage_pct"]) / 100.0)


def score_key(row):
    return (int(row["home_score"]), int(row["away_score"]))


def predict_distribution(candidates, k, temperature, weighted=True):
    selected = candidates[:k]
    if not selected:
        return None
    distances = [effective_distance(row) for row in selected]
    floor = min(distances)
    weights = [
        math.exp(-max(0.0, distance - floor) / temperature) if weighted else 1.0
        for distance in distances
    ]
    total_weight = sum(weights)
    if total_weight <= 0:
        return None
    probabilities = defaultdict(float)
    expected_home = expected_away = 0.0
    for row, weight in zip(selected, weights):
        probability = weight / total_weight
        probabilities[score_key(row)] += probability
        expected_home += probability * int(row["home_score"])
        expected_away += probability * int(row["away_score"])
    ranked = sorted(probabilities.items(), key=lambda item: (-item[1], item[0][0] + item[0][1], item[0]))
    return {
        "ranked_scores": ranked,
        "predicted_score": ranked[0][0],
        "expected_home_goals": expected_home,
        "expected_away_goals": expected_away,
        "actual_score_probability": None,
        "neighbors_used": len(selected),
    }


def predict_nearest(candidates):
    if not candidates:
        return None
    row = candidates[0]
    return {
        "ranked_scores": [(score_key(row), 1.0)],
        "predicted_score": score_key(row),
        "expected_home_goals": float(row["home_score"]),
        "expected_away_goals": float(row["away_score"]),
        "neighbors_used": 1,
    }


def evaluate(prediction, actual):
    ph, pa = prediction["predicted_score"]
    ah, aa = actual
    ranked = prediction["ranked_scores"]
    probabilities = dict(ranked)
    p_actual = max(1e-9, probabilities.get(actual, 0.0))
    return {
        "exact_hit": int((ph, pa) == actual),
        "top3_hit": int(any(score == actual for score, _ in ranked[:3])),
        "home_goal_abs_error": abs(float(prediction["expected_home_goals"]) - ah),
        "away_goal_abs_error": abs(float(prediction["expected_away_goals"]) - aa),
        "total_goal_abs_error": abs(
            float(prediction["expected_home_goals"]) + float(prediction["expected_away_goals"]) - ah - aa
        ),
        "scoreline_log_loss": -math.log(p_actual),
        "predicted_score": f"{ph}-{pa}",
        "actual_score": f"{ah}-{aa}",
    }


def aggregate(rows, prefix):
    n = len(rows)
    if not n:
        return {"n": 0}
    out = {"n": n}
    for metric in ("exact_hit", "top3_hit"):
        out[metric + "_pct"] = round(100.0 * sum(r[prefix][metric] for r in rows) / n, 2)
    for metric in ("home_goal_abs_error", "away_goal_abs_error", "total_goal_abs_error", "scoreline_log_loss"):
        out[metric] = round(sum(r[prefix][metric] for r in rows) / n, 4)
    return out


def wilson_interval(successes, n, z=1.96):
    if n <= 0:
        return [None, None]
    p = successes / n
    denom = 1 + z*z/n
    center = (p + z*z/(2*n)) / denom
    half = z * math.sqrt((p*(1-p) + z*z/(4*n))/n) / denom
    return [round(max(0.0, center-half)*100, 2), round(min(1.0, center+half)*100, 2)]


def choose_hyperparameters(train_rows):
    trials = []
    for k in NEIGHBOR_COUNTS:
        for temperature in TEMPERATURES:
            evaluated = []
            for row in train_rows:
                candidates = row["candidates"]
                prediction = predict_distribution(candidates, k, temperature, weighted=True)
                if prediction is None:
                    continue
                evaluated.append(evaluate(prediction, row["actual"]))
            if not evaluated:
                continue
            n = len(evaluated)
            exact = sum(x["exact_hit"] for x in evaluated) / n
            top3 = sum(x["top3_hit"] for x in evaluated) / n
            goal_error = sum(x["total_goal_abs_error"] for x in evaluated) / n
            log_loss = sum(x["scoreline_log_loss"] for x in evaluated) / n
            trials.append({
                "k": k, "temperature": temperature, "n": n,
                "exact_hit_pct": round(exact*100, 3),
                "top3_hit_pct": round(top3*100, 3),
                "total_goal_abs_error": round(goal_error, 4),
                "scoreline_log_loss": round(log_loss, 4),
            })
    if not trials:
        return {"k": 50, "temperature": 0.02}, []
    # Probability quality is the primary objective; hit rate is secondary.
    best = sorted(trials, key=lambda x: (
        x["scoreline_log_loss"], -x["top3_hit_pct"],
        x["total_goal_abs_error"], -x["exact_hit_pct"], x["k"], x["temperature"]
    ))[0]
    return {"k": best["k"], "temperature": best["temperature"]}, trials


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    history, archive_stats = backend.historical_market_index()
    prepared = prepare_entries(history)
    targets = select_target_sample(prepared)
    if len(targets) < 30:
        raise SystemExit(f"Only {len(targets)} eligible target matches; at least 30 are required.")

    target_rows = []
    skipped = 0
    for index, target in enumerate(targets, 1):
        ranks = rank_candidates(target, prepared)
        candidates = ranks.get("raw_relative") or []
        if not candidates:
            skipped += 1
            continue
        target_rows.append({
            "event_id": str(target["entry"].get("event_id")),
            "date": target["entry"].get("date"),
            "home_team": target["entry"].get("home_team") or "",
            "away_team": target["entry"].get("away_team") or "",
            "league": target.get("league") or "Unknown",
            "actual": (target["home_score"], target["away_score"]),
            "candidates": candidates[:100],
        })
        if index % 20 == 0:
            print(f"Prepared {index}/{len(targets)} target fixtures...")

    if len(target_rows) < 30:
        raise SystemExit(f"Only {len(target_rows)} targets had eligible prior analogues.")

    split = max(1, min(len(target_rows)-1, int(len(target_rows)*TRAIN_FRACTION)))
    train_rows, test_rows = target_rows[:split], target_rows[split:]
    params, tuning = choose_hyperparameters(train_rows)
    k, temperature = params["k"], params["temperature"]

    output_rows = []
    for row in test_rows:
        candidates = row["candidates"]
        weighted = predict_distribution(candidates, k, temperature, weighted=True)
        unweighted = predict_distribution(candidates, k, temperature, weighted=False)
        nearest = predict_nearest(candidates)
        output_rows.append({
            "event_id": row["event_id"], "date": row["date"],
            "match": f"{row['home_team']} - {row['away_team']}",
            "league": row["league"],
            "actual_score": f"{row['actual'][0]}-{row['actual'][1]}",
            "weighted_knn": evaluate(weighted, row["actual"]),
            "unweighted_topk_mode": evaluate(unweighted, row["actual"]),
            "nearest_analogue": evaluate(nearest, row["actual"]),
            "weighted_top5_hit": int(any(score == row["actual"] for score, _ in weighted["ranked_scores"][:5])),
            "weighted_top5_probability_mass_pct": round(sum(p for _, p in weighted["ranked_scores"][:5])*100, 2),
            "weighted_top5_scores": [
                {"score": f"{s[0]}-{s[1]}", "probability_pct": round(p*100, 2)}
                for s,p in weighted["ranked_scores"][:5]
            ],
            "expected_home_goals": round(weighted["expected_home_goals"], 3),
            "expected_away_goals": round(weighted["expected_away_goals"], 3),
            "neighbors_used": weighted["neighbors_used"],
            "nearest_analogue_score": candidates[0]["score"],
            "nearest_analogue_distance_pct": round(candidates[0]["mean_relative_error"]*100, 4),
            "nearest_analogue_coverage_pct": round(candidates[0]["coverage_pct"], 2),
        })

    metrics = {
        "weighted_knn": aggregate(output_rows, "weighted_knn"),
        "top5_hit_pct": round(100.0 * sum(r["weighted_top5_hit"] for r in output_rows) / len(output_rows), 2),
        "probability_calibration": {
            "top1_mean_probability_pct": round(sum(r["weighted_top5_scores"][0]["probability_pct"] for r in output_rows) / len(output_rows), 2),
            "top1_observed_hit_pct": round(100.0 * sum(r["weighted_knn"]["exact_hit"] for r in output_rows) / len(output_rows), 2),
            "top3_mean_probability_mass_pct": round(sum(sum(x["probability_pct"] for x in r["weighted_top5_scores"][:3]) for r in output_rows) / len(output_rows), 2),
            "top3_observed_hit_pct": round(100.0 * sum(r["weighted_knn"]["top3_hit"] for r in output_rows) / len(output_rows), 2),
            "top5_mean_probability_mass_pct": round(sum(r["weighted_top5_probability_mass_pct"] for r in output_rows) / len(output_rows), 2),
            "top5_observed_hit_pct": round(100.0 * sum(r["weighted_top5_hit"] for r in output_rows) / len(output_rows), 2),
        },
        "unweighted_topk_mode": aggregate(output_rows, "unweighted_topk_mode"),
        "nearest_analogue": aggregate(output_rows, "nearest_analogue"),
    }
    weighted_hits = sum(r["weighted_knn"]["exact_hit"] for r in output_rows)
    n_test = len(output_rows)
    summary = {
        "method": "Odds-distance weighted k-nearest-neighbour scoreline distribution",
        "target_sample_cap": MAX_TARGETS,
        "targets_sampled": len(targets),
        "targets_evaluated": len(target_rows),
        "targets_skipped_no_prior_candidate": skipped,
        "chronological_calibration_targets": len(train_rows),
        "chronological_holdout_targets": n_test,
        "holdout_start_date": test_rows[0]["date"] if test_rows else None,
        "prior_archive_matches_indexed": len(history),
        "scored_matches_with_opening_odds": len(prepared),
        "archive_stats": archive_stats,
        "selected_hyperparameters": params,
        "calibration_grid": tuning,
        "holdout_metrics": metrics,
        "weighted_knn_exact_hit_wilson_95_ci_pct": wilson_interval(weighted_hits, n_test),
        "candidate_rule": "Only completed scored archive matches with kickoff strictly before the target are eligible; minimum 50% target-selection coverage.",
        "ranking_rule": "Candidates are ranked using raw mean relative opening-odds error and coverage only. Historical scores are used only to form the weighted scoreline distribution and evaluate predictions.",
        "weight_rule": f"w = exp(-(mean_relative_odds_error + {COVERAGE_PENALTY}*(1-market_coverage))/temperature); normalized across top K neighbours.",
        "selection_rule": "At most 200 target fixtures, sampled chronologically across the archive. First 70% calibrates K and temperature; final 30% is untouched holdout.",
        "api_usage": "None. BSD API key is blank and the script reads only committed archive files.",
    }

    (OUT/"summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT/"predictions.json").write_text(json.dumps(output_rows, ensure_ascii=False, indent=2), encoding="utf-8")
    with (OUT/"predictions.csv").open("w", newline="", encoding="utf-8-sig") as f:
        flat = []
        for row in output_rows:
            flat.append({
                "event_id": row["event_id"], "date": row["date"], "match": row["match"],
                "league": row["league"], "actual_score": row["actual_score"],
                "weighted_knn_score": row["weighted_knn"]["predicted_score"],
                "weighted_knn_exact_hit": row["weighted_knn"]["exact_hit"],
                "weighted_knn_top3_hit": row["weighted_knn"]["top3_hit"],
                "expected_home_goals": row["expected_home_goals"],
                "expected_away_goals": row["expected_away_goals"],
                "nearest_analogue_score": row["nearest_analogue_score"],
                "nearest_analogue_distance_pct": row["nearest_analogue_distance_pct"],
                "nearest_analogue_coverage_pct": row["nearest_analogue_coverage_pct"],
                "top5_scorelines": json.dumps(row["weighted_top5_scores"], ensure_ascii=False),
            })
        writer = csv.DictWriter(f, fieldnames=list(flat[0].keys()))
        writer.writeheader()
        writer.writerows(flat)

    lines = [
        "# Yeni skor modeli — 200 maç sınırı", "",
        f"- Hedef örneklemi: {len(targets)} (üst sınır {MAX_TARGETS})",
        f"- Değerlendirilen: {len(target_rows)}; öncül adayı olmayan: {skipped}",
        f"- Kronolojik kalibrasyon / holdout: {len(train_rows)} / {len(test_rows)}",
        f"- Holdout başlangıcı: {summary['holdout_start_date']}",
        f"- Önceki arşiv maçları: {len(history)}; skor + açılış oranı olan: {len(prepared)}",
        f"- Seçilen K: {k}; sıcaklık: {temperature}",
        "- Hedef maçtan sonraki maçlar ve aynı başlama zamanlı maçlar aday havuzuna alınmadı.",
        "- BSD API çağrısı yapılmadı; yalnızca arşiv dosyaları okundu.", "",
        "## Holdout karşılaştırması", "",
        "| Model | Tam skor isabeti | İlk 3 skor olasılığında | Ev sahibi gol MAE | Deplasman gol MAE | Toplam gol MAE | Skor log-loss |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, label in (
        ("weighted_knn", "Ağırlıklı KNN skor modeli"),
        ("unweighted_topk_mode", "Ağırlıksız KNN modu"),
        ("nearest_analogue", "En yakın tek geçmiş maç"),
    ):
        m = metrics[name]
        lines.append(
            f"| {label} | {m.get('exact_hit_pct',0):.2f}% | {m.get('top3_hit_pct',0):.2f}% | "
            f"{m.get('home_goal_abs_error',0):.3f} | {m.get('away_goal_abs_error',0):.3f} | "
            f"{m.get('total_goal_abs_error',0):.3f} | {m.get('scoreline_log_loss',0):.3f} |"
        )
    lines += [
        "", f"- Ağırlıklı KNN tam skor isabeti için Wilson %95 güven aralığı: {summary['weighted_knn_exact_hit_wilson_95_ci_pct']}.",
        "- Kalibrasyon tablosu ve maç bazlı tahminler ek dosyalarda.",
        "- Bu küçük holdout keşifsel kanıt sağlar; modelin genellenebilir üstünlüğünü tek başına kanıtlamaz.",
    ]
    (OUT/"summary.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    print((OUT/"summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
