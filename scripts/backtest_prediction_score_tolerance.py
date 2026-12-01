#!/usr/bin/env python3
"""Offline tolerance sweep for the four Tahmin Skor ranking formulas."""
# This analysis uses archived snapshots only; it never requests live API data.
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

from backtest_prediction_score_families import (
    TOLERANCE_GRID, aggregate_metrics, parse_datetime, prepare_entries,
    rank_candidates, select_target_sample,
)
import app as backend

METHODS = ("raw_relative", "family_relative", "family_js", "family_js_penalty")
MAX_TARGETS = max(1, int(os.environ.get("TOLERANCE_MAX_TARGETS", "2000")))
OUT = Path(os.environ.get("TOLERANCE_OUTPUT_DIR", "tolerance-results"))


def summarize(rows):
    n = len(rows)
    out = {"targets": n}
    for tol in TOLERANCE_GRID:
        key = f"{tol:.4f}"
        values = [r["mean_match_pct"][key] for r in rows]
        out[key] = {
            "mean_market_match_pct": round(sum(values) / len(values), 3) if values else None,
            "analogue_pass_50_pct": round(100 * sum(r["pass_50"][key] for r in rows) / n, 2) if n else None,
            "analogue_pass_70_pct": round(100 * sum(r["pass_70"][key] for r in rows) / n, 2) if n else None,
        }
    for field in ("p50", "p75", "p90"):
        vals = [r[field] for r in rows]
        out[f"relative_error_{field}"] = round(sum(vals) / len(vals), 5) if vals else None
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    history, archive_stats = backend.historical_market_index()
    prepared = prepare_entries(history)
    targets = select_target_sample(prepared[:]) if len(prepared) <= MAX_TARGETS else None
    if targets is None:
        if MAX_TARGETS == 1:
            targets = [prepared[-1]]
        else:
            indexes = {round(i * (len(prepared) - 1) / (MAX_TARGETS - 1)) for i in range(MAX_TARGETS)}
            targets = [prepared[i] for i in sorted(indexes)]

    split = max(1, min(len(targets) - 1, int(len(targets) * 0.70))) if len(targets) > 1 else len(targets)
    split_dt = targets[split]["date_dt"] if split < len(targets) else None
    all_rows = []
    skipped = 0

    for idx, target in enumerate(targets):
        ranks = rank_candidates(target, prepared)
        if not ranks["raw_relative"]:
            skipped += 1
            continue
        target_id = str(target["entry"].get("event_id"))
        target_date = target["entry"].get("date")
        for method in METHODS:
            top = ranks[method][:2]
            if not top:
                continue
            mean_match = {}
            pass_50 = {}
            pass_70 = {}
            for tol in TOLERANCE_GRID:
                key = f"{tol:.4f}"
                shares = [candidate["tolerance_match_pct_grid"][key] for candidate in top]
                mean_match[key] = sum(shares) / len(shares)
                pass_50[key] = sum(value >= 50.0 for value in shares) / len(shares)
                pass_70[key] = sum(value >= 70.0 for value in shares) / len(shares)
            all_rows.append({
                "target_event_id": target_id,
                "date": target_date,
                "league": target["league"],
                "method": method,
                "mean_match_pct": mean_match,
                "pass_50": pass_50,
                "pass_70": pass_70,
                "p50": sum(c["relative_error_p50"] for c in top) / len(top),
                "p75": sum(c["relative_error_p75"] for c in top) / len(top),
                "p90": sum(c["relative_error_p90"] for c in top) / len(top),
            })
        if (idx + 1) % 100 == 0:
            print(f"Processed {idx + 1}/{len(targets)} targets")

    test_rows = [r for r in all_rows if split_dt is not None and parse_datetime(r["date"]) >= split_dt]
    if split_dt is None:
        test_rows = all_rows
    by_method = {
        method: summarize([r for r in test_rows if r["method"] == method])
        for method in METHODS
    }

    # Stability by chronological thirds and by leagues with at least 50 targets.
    dated = sorted({r["target_event_id"]: parse_datetime(r["date"]) for r in test_rows}.items(), key=lambda x: x[1])
    ids = [event_id for event_id, _ in dated]
    thirds = [set(ids[i * len(ids) // 3:(i + 1) * len(ids) // 3]) for i in range(3)]
    temporal = {}
    for method in METHODS:
        temporal[method] = {
            f"period_{i+1}": summarize([r for r in test_rows if r["method"] == method and r["target_event_id"] in cohort])
            for i, cohort in enumerate(thirds)
        }
    league_ids = defaultdict(set)
    for row in test_rows:
        league_ids[row["league"]].add(row["target_event_id"])
    leagues = {}
    for league, cohort in sorted(league_ids.items()):
        if len(cohort) >= 50:
            leagues[league] = {
                method: summarize([r for r in test_rows if r["method"] == method and r["league"] == league])
                for method in METHODS
            }

    summary = {
        "archive": archive_stats,
        "prepared_matches": len(prepared),
        "sampled_targets": len(targets),
        "evaluated_targets": len({r["target_event_id"] for r in all_rows}),
        "skipped_targets": skipped,
        "chronological_test_start": split_dt.isoformat() if split_dt else None,
        "test_targets": len({r["target_event_id"] for r in test_rows}),
        "methods": list(METHODS),
        "tolerance_grid_relative_difference": list(TOLERANCE_GRID),
        "holdout": by_method,
        "chronological_thirds": temporal,
        "leagues_minimum_50_targets": leagues,
        "interpretation": (
            "Tolerance changes only the displayed within-tolerance match share; it does not change candidate ranking "
            "or score-hit metrics. Choose a threshold from a stable plateau across formulas, chronological thirds, "
            "and leagues—not by maximizing match percentage."
        ),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Tahmin Skor — tolerans sağlamlık taraması", "",
        f"- Hazırlanan maç: {len(prepared)}",
        f"- Hedef örneklem: {len(targets)}; değerlendirilen: {summary['evaluated_targets']}; atlanan: {skipped}",
        f"- Kronolojik holdout başlangıcı: {summary['chronological_test_start']}",
        f"- Holdout hedef sayısı: {summary['test_targets']}",
        "- Her formül için her hedef maçın ilk iki analoğu incelendi.",
        "- Tolerans sıralamayı değiştirmez; yalnızca ortak oranların yüzde kaçının eşik içinde kaldığını ölçer.",
        "", "## Holdout — tolerans karşılaştırması", "",
        "| Formül | Tolerans | Ortalama oran eşleşmesi | Analogların ≥%50 seçimi eşleşen payı | Analogların ≥%70 seçimi eşleşen payı | p75 göreli fark | p90 göreli fark |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method in METHODS:
        for tol in TOLERANCE_GRID:
            key = f"{tol:.4f}"
            m = by_method[method][key]
            lines.append(
                f"| {method} | {tol*100:.2f}% | {m['mean_market_match_pct']}% | "
                f"{m['analogue_pass_50_pct']}% | {m['analogue_pass_70_pct']}% | "
                f"{by_method[method]['relative_error_p75']} | {by_method[method]['relative_error_p90']} |"
            )
    lines += ["", "## Dönem kararlılığı", "",
              "Her formül için kronolojik holdout üç eşit hedef dilimine ayrıldı. Her hücre toleransın ortalama eşleşme yüzdesidir.", ""]
    for method in METHODS:
        lines += [f"### {method}", "", "| Dönem | " + " | ".join(f"{tol*100:.2f}%" for tol in TOLERANCE_GRID) + " |",
                  "|---|" + "---:|" * len(TOLERANCE_GRID)]
        for period, metrics in temporal[method].items():
            lines.append("| " + period + " | " + " | ".join(
                str(metrics[f"{tol:.4f}"]['mean_market_match_pct']) for tol in TOLERANCE_GRID
            ) + " |")
        lines.append("")
    lines += [
        "## Karar kuralı", "",
        "Tek bir eşik en yüksek eşleşme yüzdesine bakılarak seçilmemelidir. Aday eşik; dört formülde ve üç zaman diliminde benzer davranmalı, lig bazında aşırı sapma üretmemeli ve eşik küçük değiştiğinde sonuçları keskin biçimde değiştirmemelidir.",
        "Bu rapor, skor tahmin doğruluğunun toleransla arttığını iddia etmez; tolerans mevcut sıralama formülünün parçası değildir.",
    ]
    (OUT / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
