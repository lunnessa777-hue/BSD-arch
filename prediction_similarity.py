"""Consistent, offline market-similarity metrics for archived opening odds.

All distances are computed from exact market-selection identities. No scores,
network calls, or closing prices participate in candidate ranking.
"""
from __future__ import annotations

from math import log, sqrt
from collections.abc import Mapping


def market_family(identity: str):
    """Return (market, period, line) and outcome|push from a JSON identity."""
    import json

    try:
        parts = json.loads(identity)
        if isinstance(parts, list) and len(parts) >= 5:
            return (
                (
                    str(parts[0]).strip().lower(),
                    str(parts[1]).strip().lower(),
                    str(parts[2]).strip().lower(),
                ),
                f"{parts[3]}|{parts[4]}",
            )
    except (TypeError, ValueError, json.JSONDecodeError):
        pass
    # Malformed identities must not all collapse into one artificial family.
    return (("unparsed", str(identity), ""), str(identity))


def _price(value):
    """Read a valid decimal price from a scalar or archive row."""
    if isinstance(value, Mapping):
        value = value.get("price")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not (result > 1.0 and result < float("inf")):
        return None
    return result


def jensen_shannon_distance(p, q):
    """Square-root Jensen–Shannon divergence, normalized to [0, 1]."""
    if len(p) != len(q) or not p:
        return None
    p_sum, q_sum = sum(p), sum(q)
    if p_sum <= 0 or q_sum <= 0:
        return None
    eps = 1e-15
    p = [max(eps, value / p_sum) for value in p]
    q = [max(eps, value / q_sum) for value in q]
    middle = [(a + b) / 2.0 for a, b in zip(p, q)]
    divergence = (
        sum(a * log(a / m) for a, m in zip(p, middle))
        + sum(b * log(b / m) for b, m in zip(q, middle))
    ) / (2.0 * log(2.0))
    return sqrt(max(0.0, min(1.0, divergence)))


def compare_market_sets(reference, candidate):
    """Calculate all four distances and coverage diagnostics for one candidate.

    1. raw_relative: mean absolute log ratio over common selections.
    2. family_relative: equal-weight mean of per-family mean absolute log ratios.
    3. family_js: equal-weight mean JS distance for complete, identical outcome sets.
    4. family_js_penalty: JS distance with each non-comparable eligible family
       assigned the maximum possible JS distance (1.0).

    A market family is market + period + line. JS is evaluated only when the
    candidate contains exactly the same outcome set as the reference family;
    this avoids silently renormalizing an incomplete subset as a full market.
    """
    ref = {str(k): p for k, v in (reference or {}).items() if (p := _price(v)) is not None}
    old = {str(k): p for k, v in (candidate or {}).items()
           if not str(k).endswith("::closing") and (p := _price(v)) is not None}
    total = len(ref)
    if not total:
        return None

    common_ids = sorted(set(ref) & set(old))
    common = len(common_ids)
    if not common:
        return None

    log_errors = [abs(log(old[key] / ref[key])) for key in common_ids]
    relative_errors = [abs(old[key] / ref[key] - 1.0) for key in common_ids]
    exact = sum(1 for key in common_ids if old[key] == ref[key])

    ref_families = {}
    old_families = {}
    for identity, price in ref.items():
        family, outcome = market_family(identity)
        ref_families.setdefault(family, {})[outcome] = price
    for identity, price in old.items():
        family, outcome = market_family(identity)
        old_families.setdefault(family, {})[outcome] = price

    family_log_distances = []
    family_hits = 0
    js_distances = []
    js_eligible = 0
    for family, ref_outcomes in ref_families.items():
        old_outcomes = old_families.get(family, {})
        shared = sorted(set(ref_outcomes) & set(old_outcomes))
        if shared:
            family_hits += 1
            family_log_distances.append(
                sum(abs(log(old_outcomes[o] / ref_outcomes[o])) for o in shared) / len(shared)
            )

        # A probability distribution needs at least two outcomes. It is only
        # comparable when both matches have the same complete outcome set.
        if len(ref_outcomes) >= 2:
            js_eligible += 1
            if set(old_outcomes) == set(ref_outcomes):
                outcomes = sorted(ref_outcomes)
                p = [1.0 / ref_outcomes[o] for o in outcomes]
                q = [1.0 / old_outcomes[o] for o in outcomes]
                distance = jensen_shannon_distance(p, q)
                if distance is not None:
                    js_distances.append(distance)

    family_count = len(ref_families)
    family_coverage = family_hits / family_count if family_count else 0.0
    candidate_family_count = len(old_families)
    candidate_family_hits = sum(
        1 for family, outcomes in old_families.items()
        if set(outcomes) & set(ref_families.get(family, {}))
    )
    candidate_family_coverage = (
        candidate_family_hits / candidate_family_count if candidate_family_count else 0.0
    )
    js_comparable_families = len(js_distances)
    js_coverage = js_comparable_families / js_eligible if js_eligible else 0.0
    candidate_js_eligible = sum(1 for outcomes in old_families.values() if len(outcomes) >= 2)
    candidate_js_coverage = (
        js_comparable_families / candidate_js_eligible if candidate_js_eligible else 0.0
    )
    mean_js = sum(js_distances) / len(js_distances) if js_distances else float("inf")
    # Missing/incomplete eligible families are assigned distance 1, the
    # maximum of the normalized JS metric. No hand-picked penalty constants.
    js_penalty = (
        (sum(js_distances) + (js_eligible - len(js_distances))) / js_eligible
        if js_eligible else float("inf")
    )

    return {
        "common": common,
        "total": total,
        "coverage": common / total,
        "candidate_total": len(old),
        "candidate_coverage": common / len(old) if old else 0.0,
        "family_count": family_count,
        "family_coverage": family_coverage,
        "candidate_family_count": candidate_family_count,
        "candidate_family_coverage": candidate_family_coverage,
        "js_eligible_families": js_eligible,
        "js_comparable_families": js_comparable_families,
        "js_family_coverage": js_coverage,
        "candidate_js_eligible_families": candidate_js_eligible,
        "candidate_js_family_coverage": candidate_js_coverage,
        "exact": exact,
        "mean_log_error": sum(log_errors) / common,
        "mean_relative_error": sum(relative_errors) / common,
        "family_mean_log_error": (
            sum(family_log_distances) / len(family_log_distances)
            if family_log_distances else float("inf")
        ),
        "family_js_distance": mean_js,
        "family_js_penalty_score": js_penalty,
        "mean_absolute_odds_difference": (
            sum(abs(old[key] - ref[key]) for key in common_ids) / common
        ),
    }


def rank_key(metrics, method):
    """Rank strictly by the selected formula distance; diagnostics never break ties."""
    if method == "family_relative":
        return (metrics["family_mean_log_error"],)
    if method == "family_js":
        return (metrics["family_js_distance"],)
    if method == "family_js_penalty":
        return (metrics["family_js_penalty_score"],)
    return (metrics["mean_log_error"],)
