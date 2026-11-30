#!/usr/bin/env python3
"""Walk-forward backtest for the 03 / Tahmin skor ranking methods.

Uses only the checked-in gzip archive. No BSD API calls. For each target fixture,
all candidates are strictly earlier than the target; target scores are read only
after rankings have been produced.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app

MIN_MARKETS = 12
MIN_COVERAGE = 0.50
MAX_TARGETS = 400
TOP_K = (1, 3, 5, 10)


def as_date(value):
    if not value:
        return None
    try:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except (TypeError, ValueError):
        try:
            return date.fromisoformat(str(value)[:10])
        except (TypeError, ValueError):
            return None


def opening_markets(entry):
    result = {}
    for identity, item in (entry.get("markets") or {}).items():
        if str(identity).endswith("::closing") or item.get("price_type") == "closing":
            continue
        try:
            price = float(item.get("price"))
        except (TypeError, ValueError):
            continue
        if math.isfinite(price) and price > 1:
            result[identity] = {**item, "price": price}
    return result


def score_pair(entry):
    try:
        h, a = int(entry.get("home_score")), int(entry.get("away_score"))
        if h < 0 or a < 0:
            return None
        return h, a
    except (TypeError, ValueError):
        return None


def score_distance(predicted, actual):
    return abs(predicted[0] - actual[0]) + abs(predicted[1] - actual[1])


def baseline_rank(target_markets, candidates):
    """Existing Tahmin skor logic, isolated for reproducible comparison."""
    total = len(target_markets)
    minimum = max(1, math.ceil(total * MIN_COVERAGE))
    ranked = []
    for entry, markets in candidates:
        common = exact = within = permuted = matched = 0
        quality = 0.0
        for key, current in target_markets.items():
            previous = markets.get(key)
            if previous is None:
                continue
            common += 1
            delta = abs(current["price"] - previous["price"])
            is_exact = delta < 0.0005
            is_within = delta <= 0.004
            # Existing permutation rule: same integer part + same sorted 3 digits.
            c = f"{current['price']:.3f}".split(".")
            p = f"{previous['price']:.3f}".split(".")
            is_perm = c[0] == p[0] and sorted(c[1]) == sorted(p[1])
            exact += int(is_exact)
            within += int(is_within)
            permuted += int(is_perm and not is_exact)
            matched += int(is_within or is_perm)
            if is_exact:
                quality += 1.0
            elif is_within:
                quality += 1.0 - 0.5 * (delta / 0.004)
            elif is_perm and delta > 0:
                quality += 0.5 * (0.004 / delta)
        if common < minimum:
            continue
        ranked.append((quality / total, matched / total, common / total, entry))
    ranked.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    return ranked


def group_profile(markets):
    groups = defaultdict(lambda: defaultdict(dict))
    for key, item in markets.items():
        family = (
            str(item.get("market") or "").strip().casefold(),
            str(item.get("period") or "full_time").strip().casefold(),
        )
        line = str(item.get("line")) if item.get("line") is not None else "__no_line__"
        groups[family][line][key] = item["price"]
    return groups


def normalized_inverse(prices):
    inv = [1.0 / p for p in prices]
    total = sum(inv)
    return [v / total for v in inv] if total else []


def js_similarity(p, q):
    m = [(a + b) / 2 for a, b in zip(p, q)]
    jsd = 0.0
    for a, b, mid in zip(p, q, m):
        if a > 0:
            jsd += 0.5 * a * math.log2(a / mid)
        if b > 0:
            jsd += 0.5 * b * math.log2(b / mid)
    return max(0.0, min(1.0, 1.0 - math.sqrt(max(0.0, jsd))))


def profile_rank(target_markets, candidates, metric="js"):
    """Family-balanced de-vigged probability-profile similarity."""
    ref = group_profile(target_markets)
    families = len(ref)
    if not families:
        return []
    min_families = max(1, math.ceil(families * MIN_COVERAGE))
    ranked = []
    for entry, markets in candidates:
        old = group_profile(markets)
        family_scores = []
        covered = 0
        for family, lines in ref.items():
            line_scores = []
            family_covered = False
            for line, outcomes in lines.items():
                previous = old.get(family, {}).get(line, {})
                shared = [key for key in outcomes if key in previous]
                if len(shared) < 2:
                    line_scores.append(0.0)
                    continue
                family_covered = True
                p = normalized_inverse([outcomes[k] for k in shared])
                q = normalized_inverse([previous[k] for k in shared])
                if metric == "js":
                    sim = js_similarity(p, q)
                else:
                    tv = 0.5 * sum(abs(a - b) for a, b in zip(p, q))
                    sim = 1.0 - tv
                line_scores.append(sim * len(shared) / len(outcomes))
            family_scores.append(sum(line_scores) / len(lines))
            covered += int(family_covered)
        if covered < min_families:
            continue
        ranked.append((sum(family_scores) / families, covered / families, 0.0, entry))
    ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return ranked


def evaluate(method, targets, all_candidates):
    rows = []
    for target in targets:
        target_date = as_date(target.get("date"))
        target_score = score_pair(target)
        markets = opening_markets(target)
        if target_date is None or target_score is None or len(markets) < MIN_MARKETS:
            continue
        prior = [
            (entry, candidate_markets)
            for entry, candidate_markets in all_candidates
            if entry.get("event_id") != target.get("event_id")
            and (d := as_date(entry.get("date"))) is not None
            and d < target_date
            and score_pair(entry) is not None
        ]
        if not prior:
            continue
        ranked = method(markets, prior)
        if not ranked:
            continue
        predictions = [score_pair(item[3]) for item in ranked]
        predictions = [p for p in predictions if p is not None]
        if not predictions:
            continue
        rows.append({
            "target": target,
            "actual": target_score,
            "ranked": predictions,
            "candidate_count": len(prior),
            "ranked_count": len(predictions),
            "top1_distance": score_distance(predictions[0], target_score),
            "top3_best_distance": min(score_distance(p, target_score) for p in predictions[:3]),
            "top5_best_distance": min(score_distance(p, target_score) for p in predictions[:5]),
        })
    n = len(rows)
    summary = {"targets_tested": n}
    for k in TOP_K:
        summary[f"exact_score_hit_top{k}_pct"] = (
            100.0 * sum(any(p == row["actual"] for p in row["ranked"][:k]) for row in rows) / n
            if n else None
        )
    summary["top1_goal_error_mae"] = (
        sum(row["top1_distance"] for row in rows) / n if n else None
    )
    summary["top3_best_goal_error_mae"] = (
        sum(row["top3_best_distance"] for row in rows) / n if n else None
    )
    summary["top5_best_goal_error_mae"] = (
        sum(row["top5_best_distance"] for row in rows) / n if n else None
    )
    summary["median_top1_goal_error"] = (
        sorted(row["top1_distance"] for row in rows)[n // 2] if n else None
    )
    return summary, rows


def main():
    history, stats = app.historical_market_index()
    eligible = []
    for entry in history:
        markets = opening_markets(entry)
        if markets and score_pair(entry) is not None and as_date(entry.get("date")):
            eligible.append((entry, markets))
    eligible.sort(key=lambda x: as_date(x[0].get("date")))
    # Latest chronological targets, with strictly earlier candidate pools.
    targets = [entry for entry, _ in eligible[-MAX_TARGETS:]]
    methods = {
        "existing_tolerance_permutation": baseline_rank,
        "family_probability_js": lambda m, c: profile_rank(m, c, "js"),
        "family_probability_total_variation": lambda m, c: profile_rank(m, c, "tv"),
    }
    report = {
        "archive_stats": stats,
        "eligible_scored_fixtures": len(eligible),
        "target_window": {
            "first": str(as_date(targets[0].get("date"))) if targets else None,
            "last": str(as_date(targets[-1].get("date"))) if targets else None,
            "max_targets": MAX_TARGETS,
        },
        "rules": {
            "minimum_opening_market_selections": MIN_MARKETS,
            "minimum_coverage": MIN_COVERAGE,
            "strictly_prior_candidates": True,
            "target_score_used_for_ranking": False,
            "bsd_api_calls": 0,
        },
        "models": {},
    }
    for name, method in methods.items():
        summary, rows = evaluate(method, targets, eligible)
        report["models"][name] = summary
        # Include a few transparent case studies for audit, not just aggregates.
        report["models"][name]["examples"] = [
            {
                "target": f"{r['target'].get('home_team')} - {r['target'].get('away_team')}",
                "date": str(as_date(r["target"].get("date"))),
                "actual": f"{r['actual'][0]}-{r['actual'][1]}",
                "top1": f"{r['ranked'][0][0]}-{r['ranked'][0][1]}",
                "top3": [f"{p[0]}-{p[1]}" for p in r["ranked"][:3]],
            }
            for r in rows[-8:]
        ]
    out = Path("backtest-results")
    out.mkdir(exist_ok=True)
    (out / "prediction-score-backtest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
