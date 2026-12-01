#!/usr/bin/env python3
"""Independent target-cohort validation for Tahmin Skor.

Reads only the committed football archive. It excludes every target fixture used
by the previous 2,000-target benchmark, then evaluates a separate earlier
calendar cohort. Candidate kickoff must be strictly before target kickoff.
"""
from __future__ import annotations

import json
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["BACKTEST_MAX_TARGETS"] = "2000"

from backtest_prediction_score_families import (  # noqa: E402
    prepare_entries, select_target_sample, rank_candidates, evaluate_ranked,
    parse_datetime,
)
import app as backend  # noqa: E402

PREVIOUS_HOLDOUT_START = datetime.fromisoformat("2026-09-20T19:00:00+00:00")
MAX_INDEPENDENT_TARGETS = 600
BOOTSTRAP_SAMPLES = 5000
OUTPUT_DIR = Path(os.environ.get("INDEPENDENT_BACKTEST_OUTPUT_DIR", "independent-backtest-results"))


def evenly_sample(items, limit):
    if len(items) <= limit:
        return list(items)
    if limit <= 1:
        return [items[-1]]
    indexes = sorted({round(i * (len(items) - 1) / (limit - 1)) for i in range(limit)})
    return [items[i] for i in indexes]


def build_independent_targets(prepared):
    previous_targets = select_target_sample(prepared)
    previous_ids = {str(row["entry"].get("event_id")) for row in previous_targets}
    # Use the distinct pre-holdout calendar period. Exclude all previously
    # benchmarked target IDs, not merely those previously scored in holdout.
    eligible = [
        row for row in prepared
        if row["date_dt"] < PREVIOUS_HOLDOUT_START
        and str(row["entry"].get("event_id")) not in previous_ids
    ]
    return evenly_sample(eligible, MAX_INDEPENDENT_TARGETS), len(previous_ids), len(eligible)


def weekly_block_bootstrap(rows, samples=BOOTSTRAP_SAMPLES, seed=20261201):
    """Paired bootstrap by target kickoff week; positive favors symmetric_log."""
    weeks = defaultdict(list)
    for row in rows:
        dt = parse_datetime(row["target_date"])
        iso = dt.isocalendar()
        weeks[(iso.year, iso.week)].append(row)
    keys = sorted(weeks)
    if not keys:
        return {}
    rng = random.Random(seed)
    metrics = {
        "top3_hit_rate_difference": lambda r: (
            r["symmetric_log"]["hit_top3"] - r["raw_relative"]["hit_top3"]),
        "top5_hit_rate_difference": lambda r: (
            r["symmetric_log"]["hit_top5"] - r["raw_relative"]["hit_top5"]),
        "top1_goal_error_improvement": lambda r: (
            r["raw_relative"]["top1_error"] - r["symmetric_log"]["top1_error"]),
    }
    output = {"weeks": len(keys), "targets": len(rows), "metrics": {}}
    for name, value in metrics.items():
        observed = [value(r) for r in rows]
        boot = []
        for _ in range(samples):
            selected = [keys[rng.randrange(len(keys))] for _ in keys]
            sampled_rows = [r for key in selected for r in weeks[key]]
            boot.append(sum(value(r) for r in sampled_rows) / len(sampled_rows))
        boot.sort()
        output["metrics"][name] = {
            "mean_difference": round(sum(observed) / len(observed), 6),
            "ci95_low": round(boot[int(0.025 * (samples - 1))], 6),
            "ci95_high": round(boot[int(0.975 * (samples - 1))], 6),
        }
    return output


def metrics_for(rows, method):
    n = len(rows)
    if not n:
        return {"n": 0}
    out = {"n": n}
    for k in (1, 3, 5, 10):
        out[f"hit_top{k}_pct"] = round(
            100 * sum(r[method][f"hit_top{k}"] for r in rows) / n, 2)
        out[f"best_error_top{k}"] = round(
            sum(r[method][f"best_error_top{k}"] for r in rows) / n, 4)
    out["top1_goal_error"] = round(
        sum(r[method]["top1_error"] for r in rows) / n, 4)
    return out


def evaluate_targets(targets, prepared):
    results = []
    for index, target in enumerate(targets, 1):
        ranks = rank_candidates(target, prepared)
        if not ranks["raw_relative"] or not ranks["symmetric_log"]:
            continue
        entry = target["entry"]
        results.append({
            "target_event_id": str(entry.get("event_id")),
            "target_date": entry.get("date"),
            "league": target["league"],
            "actual_score": f'{target["home_score"]}-{target["away_score"]}',
            "raw_relative": evaluate_ranked(ranks["raw_relative"], target),
            "symmetric_log": evaluate_ranked(ranks["symmetric_log"], target),
        })
        if index % 50 == 0:
            print(f"Evaluated {index}/{len(targets)} independent targets...")
    return results


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    history, archive_stats = backend.historical_market_index()
    prepared = prepare_entries(history)
    targets, previous_count, eligible_count = build_independent_targets(prepared)
    results = evaluate_targets(targets, prepared)

    dates = [parse_datetime(row["target_date"]) for row in results]
    folds = []
    if results:
        ordered = sorted(results, key=lambda row: parse_datetime(row["target_date"]))
        for index, chunk in enumerate(
            [ordered[i:i + max(1, (len(ordered) + 2) // 3)]
             for i in range(0, len(ordered), max(1, (len(ordered) + 2) // 3))], 1
        ):
            folds.append({
                "fold": index,
                "start": min(parse_datetime(r["target_date"]) for r in chunk).isoformat(),
                "end": max(parse_datetime(r["target_date"]) for r in chunk).isoformat(),
                "raw_relative": metrics_for(chunk, "raw_relative"),
                "symmetric_log": metrics_for(chunk, "symmetric_log"),
            })

    summary = {
        "archive": archive_stats,
        "prepared_scored_entries": len(prepared),
        "previous_benchmark_target_ids_excluded": previous_count,
        "eligible_unseen_target_ids_in_pre_holdout_period": eligible_count,
        "independent_targets_requested": len(targets),
        "independent_targets_evaluated": len(results),
        "previous_holdout_start_exclusive": PREVIOUS_HOLDOUT_START.isoformat(),
        "target_date_start": min(dates).isoformat() if dates else None,
        "target_date_end": max(dates).isoformat() if dates else None,
        "methods": ["raw_relative", "symmetric_log"],
        "overall": {
            "raw_relative": metrics_for(results, "raw_relative"),
            "symmetric_log": metrics_for(results, "symmetric_log"),
        },
        "weekly_block_paired_bootstrap": weekly_block_bootstrap(results),
        "chronological_thirds": folds,
        "leakage_controls": [
            "All target IDs from the previous 2,000-target benchmark are excluded.",
            "Target cohort is restricted to dates before the previous holdout start.",
            "Every historical candidate kickoff is strictly earlier than its target kickoff.",
            "Same-kickoff and later fixtures are excluded by the ranking function.",
            "Scores are used only after ranking to calculate evaluation metrics.",
            "Only raw_relative and symmetric_log are compared; no production files are changed.",
        ],
        "interpretation_note": (
            "This is an independent target-fixture cohort in a separate earlier calendar window, "
            "not a genuinely new future period. A future-period validation requires newly archived "
            "matches after the existing archive's latest date; this workflow makes no API calls."
        ),
    }
    (OUTPUT_DIR / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUTPUT_DIR / "match_results.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in results),
        encoding="utf-8")
    lines = [
        "# Tahmin Skor — bağımsız hedef maç kohortu",
        "",
        f"- Önceki benchmark hedef ID'leri hariç tutulan: {previous_count}",
        f"- Önceki holdout başlangıcından önce uygun, daha önce test edilmemiş hedef: {eligible_count}",
        f"- Değerlendirilen bağımsız hedef: {len(results)}",
        f"- Dönem: {summary['target_date_start']} — {summary['target_date_end']}",
        "- Aday maçlar hedef maçtan kesinlikle önce; skorlar sıralamaya girmez.",
        "",
        "## Genel sonuçlar",
        "",
        "| Formül | n | İlk 1 isabet | İlk 3 isabet | İlk 5 isabet | İlk 10 isabet | İlk 1 gol hatası |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method in ("raw_relative", "symmetric_log"):
        m = summary["overall"][method]
        lines.append(
            f"| {method} | {m['n']} | {m.get('hit_top1_pct', 0):.2f}% | "
            f"{m.get('hit_top3_pct', 0):.2f}% | {m.get('hit_top5_pct', 0):.2f}% | "
            f"{m.get('hit_top10_pct', 0):.2f}% | {m.get('top1_goal_error', 0):.4f} |")
    lines += [
        "",
        "## Haftalık blok bootstrap — eşleştirilmiş %95 güven aralığı",
        "",
        "Pozitif fark symmetric_log lehinedir. İsabet farkları oran puanı; gol hatası iyileşmesi mevcut formülün hatası eksi yeni formülün hatasıdır.",
        "",
        "| Ölçüt | Ortalama fark | %95 GA |",
        "|---|---:|---:|",
    ]
    for name, metric in summary["weekly_block_paired_bootstrap"].get("metrics", {}).items():
        lines.append(
            f"| {name} | {metric['mean_difference']:+.4f} | "
            f"[{metric['ci95_low']:+.4f}, {metric['ci95_high']:+.4f}] |")
    lines += [
        "",
        "## Kronolojik üç alt dönem",
        "",
        "| Dönem | Tarih aralığı | Maç | Raw ilk 3 | Log ilk 3 | Raw ilk 5 | Log ilk 5 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for fold in folds:
        a, b = fold["raw_relative"], fold["symmetric_log"]
        lines.append(
            f"| {fold['fold']} | {fold['start'][:10]} — {fold['end'][:10]} | {a['n']} | "
            f"{a.get('hit_top3_pct',0):.2f}% | {b.get('hit_top3_pct',0):.2f}% | "
            f"{a.get('hit_top5_pct',0):.2f}% | {b.get('hit_top5_pct',0):.2f}% |")
    lines += [
        "",
        "## Sınır",
        "",
        "Bu çalışma önceki benchmark'ta hedef olarak kullanılmamış maçlardan oluşan ayrı bir erken dönem kohortudur; gelecekteki yeni bir takvim dönemi değildir. Gerçek ileri dönem doğrulaması için arşive yeni maçların eklenmesi gerekir. Bu iş akışı BSD API çağrısı yapmaz.",
        "",
    ]
    (OUTPUT_DIR / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
