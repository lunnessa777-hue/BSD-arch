#!/usr/bin/env python3
"""Offline digit-permutation match for Fenerbahce 8-0 Eyupspor.
No BSD API calls. Uses only committed archive data.
A price is normalized to three decimal places. Its integer part is fixed;
the three fractional digits are treated as an unordered multiset.
Thus 1.850 matches 1.580 but never 5.180.
All archived consensus market selections are included, both opening and closing
prices where present. Matching is one-to-one by price-signature frequency,
independent of market label/outcome.
"""
from __future__ import annotations
import csv, json
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app

TARGET_EVENT_ID = "216000"
OUT = Path("digit-permutation-results")
OUT.mkdir(exist_ok=True)

def parse_dt(value):
    if not value: return None
    text = str(value).strip().replace("Z", "+00:00")
    try: dt = datetime.fromisoformat(text)
    except ValueError: return None
    if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

def signature(value):
    try: price = Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError): return None
    if price <= 1: return None
    integer, fraction = format(price, ".3f").split(".")
    return (integer, "".join(sorted(fraction)))

def prices_for(entry):
    values = []
    for row in (entry.get("markets") or {}).values():
        if isinstance(row, dict):
            sig = signature(row.get("price"))
            if sig is not None: values.append(sig)
    return values

def main():
    history, stats = app.historical_market_index()
    target = next((x for x in history if str(x.get("event_id")) == TARGET_EVENT_ID), None)
    if target is None: raise SystemExit(f"Target event {TARGET_EVENT_ID} not found in committed archive.")
    target_dt = parse_dt(target.get("date"))
    target_signatures = prices_for(target)
    if target_dt is None or not target_signatures: raise SystemExit("Target kickoff or target archived odds are missing.")
    target_counts = Counter(target_signatures)
    rows, eligible = [], 0
    for candidate in history:
        if str(candidate.get("event_id")) == TARGET_EVENT_ID: continue
        candidate_dt = parse_dt(candidate.get("date"))
        if candidate_dt is None or candidate_dt >= target_dt: continue
        home, away = candidate.get("home_score"), candidate.get("away_score")
        if home in (None, "") or away in (None, ""): continue
        candidate_signatures = Counter(prices_for(candidate))
        if not candidate_signatures: continue
        eligible += 1
        matched = sum((target_counts & candidate_signatures).values())
        rows.append({
            "event_id": str(candidate.get("event_id")), "date": candidate.get("date"),
            "league": candidate.get("league") or "Unknown",
            "home_team": candidate.get("home_team") or "Home",
            "away_team": candidate.get("away_team") or "Away",
            "score": f"{home}-{away}", "matched_odds": matched,
            "target_odds": len(target_signatures),
            "match_pct": round(100 * matched / len(target_signatures), 2),
            "candidate_odds": sum(candidate_signatures.values()),
        })
    rows.sort(key=lambda r: (r["matched_odds"], r["match_pct"], r["date"] or ""), reverse=True)
    top = rows[:3]
    payload = {
        "method": {
            "description": "Integer part fixed; last three decimal digits permuted as a multiset.",
            "rounding": "ROUND_HALF_UP to 3 decimal places",
            "market_identity_required": False,
            "matching": "one-to-one multiset intersection of odds signatures",
            "example_matches": ["1.850 ↔ 1.580", "1.850 ↔ 1.805"],
            "example_non_match": "1.850 ≠ 5.180",
            "price_scope": "all archived consensus opening and closing market-selection prices available",
            "historical_filter": "completed matches strictly before target kickoff",
        },
        "target": {
            "event_id": TARGET_EVENT_ID, "date": target.get("date"),
            "home_team": target.get("home_team"), "away_team": target.get("away_team"),
            "score": f'{target.get("home_score")}-{target.get("away_score")}',
            "archived_odds_count": len(target_signatures),
            "distinct_digit_signatures": len(target_counts), "archive_stats": stats,
        },
        "eligible_historical_matches": eligible, "top3": top,
    }
    (OUT / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    fields = ["event_id","date","league","home_team","away_team","score","matched_odds","target_odds","match_pct","candidate_odds"]
    with (OUT / "top3.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows(top)
    lines = [
        "# Digit Permutation Matching — Fenerbahçe 8-0 Eyüpspor", "",
        f'- Target: **{target.get("home_team")} {target.get("home_score")}-{target.get("away_score")} {target.get("away_team")}** ({target.get("date")})',
        f"- Target archived prices: **{len(target_signatures)}**",
        f"- Eligible earlier completed matches: **{eligible}**", "",
        "Rule: integer part must be identical; the three digits after the decimal point may be permuted. "
        "1.850 matches 1.580 or 1.805, but not 5.180. Odds are matched as a multiset, one-to-one; "
        "market labels are not required to be identical. Opening and closing prices are included where archived.",
        "", "| Rank | Match | Date | Score | Matched prices | Match rate |",
        "|---:|---|---|---:|---:|---:|",
    ]
    for i, row in enumerate(top, 1):
        lines.append(f'| {i} | {row["home_team"]} – {row["away_team"]} ({row["league"]}) | {row["date"]} | **{row["score"]}** | {row["matched_odds"]}/{row["target_odds"]} | {row["match_pct"]:.2f}% |')
    (OUT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))

if __name__ == "__main__": main()
