"""Archive-only retrospective score-cohort analysis for the Streamlit match finder.

This is deliberately separate from the prospective Tahmin Skor model. It uses
the selected fixture's verified final score only to choose a retrospective
comparison cohort; candidate ranking itself uses opening odds only.
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

METHODS = ("raw_relative", "family_relative", "family_js", "family_js_penalty")
FINISHED = {"finished", "complete", "completed", "ended", "ft", "full_time"}
SCORE_COHORTS = {
    (4, 4): ((4, 4), (3, 4), (5, 5), (4, 3)),
    (8, 0): ((8, 0), (7, 0), (8, 1), (7, 1)),
}
CHECKPOINTS = (0.0175, 0.02189, 0.02366, 0.03737)


def _dt(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _score(value):
    try:
        number = Decimal(str(value))
        if number.is_finite() and number >= 0 and number == number.to_integral_value():
            return int(number)
    except (InvalidOperation, TypeError, ValueError):
        pass
    return None


def _odds(value):
    try:
        number = Decimal(str(value).strip().replace(",", "."))
        if number.is_finite() and number > 1:
            return number.quantize(Decimal("0.001"))
    except (InvalidOperation, TypeError, ValueError):
        pass
    return None


def _opening(markets):
    result = {}
    for identity, item in (markets or {}).items():
        if str(identity).endswith("::closing"):
            continue
        price = _odds(item.get("price"))
        if price is not None:
            result[identity] = price
    return result


def _family(identity):
    import json
    try:
        parts = json.loads(identity)
        if isinstance(parts, list) and len(parts) >= 5:
            return (
                (str(parts[0]).lower().strip(),
                 str(parts[1]).lower().strip(),
                 str(parts[2]).lower().strip()),
                f"{parts[3]}|{parts[4]}",
            )
    except (TypeError, ValueError, json.JSONDecodeError):
        pass
    return ("unknown", "unknown", "unknown"), str(identity)


def _js_distance(p, q):
    p_sum, q_sum = sum(p), sum(q)
    if p_sum <= 0 or q_sum <= 0 or len(p) != len(q):
        return None
    p = [max(1e-15, value / p_sum) for value in p]
    q = [max(1e-15, value / q_sum) for value in q]
    middle = [(a + b) / 2 for a, b in zip(p, q)]
    divergence = (
        sum(a * math.log(a / m) for a, m in zip(p, middle))
        + sum(b * math.log(b / m) for b, m in zip(q, middle))
    ) / (2 * math.log(2))
    return math.sqrt(max(0.0, divergence))


def _compare(reference, entry, min_coverage):
    old = _opening(entry.get("markets"))
    total = len(reference)
    pairs = [(key, price, old[key]) for key, price in reference.items() if key in old]
    common = len(pairs)
    if common < max(1, math.ceil(total * min_coverage)):
        return None

    errors = [abs(float(old_price / ref_price) - 1.0) for _, ref_price, old_price in pairs]
    exact = sum(ref_price == old_price for _, ref_price, old_price in pairs)

    ref_families, old_families = defaultdict(dict), defaultdict(dict)
    for identity, price in reference.items():
        family, outcome = _family(identity)
        ref_families[family][outcome] = price
    for identity, price in old.items():
        family, outcome = _family(identity)
        old_families[family][outcome] = price

    family_relative_scores, family_js_scores = [], []
    family_hits = 0
    for family, ref_outcomes in ref_families.items():
        shared = sorted(set(ref_outcomes) & set(old_families.get(family, {})))
        if not shared:
            continue
        family_hits += 1
        family_relative_scores.append(
            sum(abs(float(old_families[family][outcome] / ref_outcomes[outcome]) - 1.0)
                for outcome in shared) / len(shared)
        )
        if len(shared) >= 2:
            distance = _js_distance(
                [1.0 / float(ref_outcomes[outcome]) for outcome in shared],
                [1.0 / float(old_families[family][outcome]) for outcome in shared],
            )
            if distance is not None:
                family_js_scores.append(distance)

    family_count = len(ref_families)
    family_coverage = family_hits / family_count if family_count else 0.0
    js_family_coverage = len(family_js_scores) / family_count if family_count else 0.0
    mean_family_relative = (
        sum(family_relative_scores) / len(family_relative_scores)
        if family_relative_scores else float("inf")
    )
    mean_family_js = (
        sum(family_js_scores) / len(family_js_scores)
        if family_js_scores else float("inf")
    )
    coverage = common / total
    sorted_errors = sorted(errors)

    def match_pct(tolerance):
        return sum(error <= tolerance for error in errors) / common * 100.0

    row = {
        "event_id": str(entry.get("event_id")),
        "date": entry.get("date"),
        "home_team": entry.get("home_team") or "",
        "away_team": entry.get("away_team") or "",
        "score": f"{entry.get('home_score')}-{entry.get('away_score')}",
        "league": entry.get("league") or "",
        "common": common,
        "target_markets": total,
        "coverage_pct": coverage * 100.0,
        "family_coverage_pct": family_coverage * 100.0,
        "js_family_coverage_pct": js_family_coverage * 100.0,
        "exact": exact,
        "mean_relative_error": sum(errors) / common,
        "family_mean_relative_error": mean_family_relative,
        "family_js_distance": mean_family_js,
        "family_js_penalty_score": mean_family_js + 0.10 * (1.0 - js_family_coverage) + 0.05 * (1.0 - coverage),
        "tolerance_for_50pct_pct": sorted_errors[math.ceil(common * 0.50) - 1] * 100.0,
        "tolerance_for_70pct_pct": sorted_errors[math.ceil(common * 0.70) - 1] * 100.0,
        "match_pct_at_1p75": match_pct(0.0175),
        "match_pct_at_2p189": match_pct(0.02189),
        "match_pct_at_2p366": match_pct(0.02366),
        "match_pct_at_3p737": match_pct(0.03737),
        "adjusted_pct_at_1p75": sum(error <= 0.0175 for error in errors) / total * 100.0,
        "adjusted_pct_at_2p189": sum(error <= 0.02189 for error in errors) / total * 100.0,
        "adjusted_pct_at_2p366": sum(error <= 0.02366 for error in errors) / total * 100.0,
        "adjusted_pct_at_3p737": sum(error <= 0.03737 for error in errors) / total * 100.0,
        "_errors": errors,
    }
    return row


def _ranking_key(row, method):
    if method == "family_relative":
        return (row["family_mean_relative_error"], -row["family_coverage_pct"],
                -row["coverage_pct"], -row["exact"], -row["common"], str(row["date"] or ""))
    if method == "family_js":
        return (row["family_js_distance"], -row["js_family_coverage_pct"],
                -row["coverage_pct"], -row["exact"], -row["common"], str(row["date"] or ""))
    if method == "family_js_penalty":
        return (row["family_js_penalty_score"], -row["js_family_coverage_pct"],
                -row["coverage_pct"], -row["exact"], -row["common"], str(row["date"] or ""))
    return (row["mean_relative_error"], -row["coverage_pct"], -row["exact"],
            -row["common"], str(row["date"] or ""))


def analyze_selected_fixture(backend, event_id, min_coverage=0.50, tolerance=0.02189):
    """Return formula rankings and tolerance metrics for supported retrospective score cohorts.

    No network/API access is performed. Both target and candidate data are read
    from the repository's existing historical archive only.
    """
    history, stats = backend.historical_market_index()
    target = next((item for item in history if str(item.get("event_id")) == str(event_id)), None)
    if target is None:
        return {"available": False, "reason": "Seçilen maç geçmiş arşiv indeksinde bulunamadı."}

    target_score = (_score(target.get("home_score")), _score(target.get("away_score")))
    if target_score not in SCORE_COHORTS:
        return {
            "available": False,
            "reason": "Bu retrospektif görünüm şu an yalnızca 4–4 ve 8–0 bitmiş hedef maçlar için tanımlı.",
            "target": target,
            "target_score": target_score,
        }

    cutoff = _dt(target.get("date"))
    if cutoff is None or str(target.get("status") or "").lower().strip() not in FINISHED:
        return {"available": False, "reason": "Hedef maçın tamamlanmış sonucu veya başlama zamanı doğrulanamadı.", "target": target}

    raw_reference = backend.get_archived_market_odds(str(event_id), archive_type="historical")
    reference = {key: _odds(item.get("price")) for key, item in raw_reference.items() if _odds(item.get("price")) is not None}
    if not reference:
        return {"available": False, "reason": "Hedef maçın açılış consensus oranları arşivde bulunamadı.", "target": target}

    allowed_scores = SCORE_COHORTS[target_score]
    cohorts = {f"{home}-{away}": [] for home, away in allowed_scores}
    aggregate = []
    for entry in history:
        if str(entry.get("event_id")) == str(event_id):
            continue
        when = _dt(entry.get("date"))
        if when is None or when >= cutoff:
            continue
        if str(entry.get("status") or "").lower().strip() not in FINISHED:
            continue
        score_pair = (_score(entry.get("home_score")), _score(entry.get("away_score")))
        if score_pair not in allowed_scores:
            continue
        row = _compare(reference, entry, min_coverage)
        if row is None:
            continue
        cohorts[f"{score_pair[0]}-{score_pair[1]}"].append(row)
        aggregate.append(row)

    if not aggregate:
        return {"available": False, "reason": "Skor grubu ve minimum pazar kapsaması koşullarını sağlayan önceki maç bulunamadı.", "target": target}

    ranked_by_group = {}
    for group, rows in cohorts.items():
        ranked_by_group[group] = {
            method: sorted(rows, key=lambda row: _ranking_key(row, method))
            for method in METHODS
        }
    aggregate_ranked = {
        method: sorted(aggregate, key=lambda row: _ranking_key(row, method))
        for method in METHODS
    }

    return {
        "available": True,
        "target": {
            "event_id": str(event_id),
            "home_team": target.get("home_team"),
            "away_team": target.get("away_team"),
            "date": target.get("date"),
            "score": f"{target_score[0]}-{target_score[1]}",
            "league": target.get("league"),
            "opening_selections": len(reference),
        },
        "allowed_scores": [f"{home}-{away}" for home, away in allowed_scores],
        "cohort_count": len(aggregate),
        "group_counts": {group: len(rows) for group, rows in cohorts.items()},
        "groups": ranked_by_group,
        "aggregate": aggregate_ranked,
        "archive_stats": stats,
        "tolerance": float(tolerance),
        "min_coverage_pct": min_coverage * 100.0,
        "methods": METHODS,
    }
