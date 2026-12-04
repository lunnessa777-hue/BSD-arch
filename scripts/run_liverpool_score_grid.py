#!/usr/bin/env python3
"""Run 125 Liverpool-Manchester United score-grid diagnostics."""
from __future__ import annotations
import json, math, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app as backend

EVENT_ID = "209641"
HOME, AWAY, ACTUAL_SCORE = "Liverpool", "Manchester United", "4-0"

def score_text(entry):
    try:
        return f"{int(float(entry.get('home_score')))}-{int(float(entry.get('away_score')))}"
    except (TypeError, ValueError):
        return "?"

def target_snapshots():
    opening = backend.get_archived_market_odds(EVENT_ID, "historical")
    path = next((p for p in backend.DATA_ROOT.rglob(f"{EVENT_ID}.json.gz") if p.parent.name == "odds"), None)
    if path is None:
        raise SystemExit(f"Odds file missing for {EVENT_ID}")
    rows = backend.read_gzip_json(path)
    closing = backend._consensus_rows(rows, "closing_decimal_odds")
    return opening, closing

def select_mode(mode, opening, closing):
    # Prefix closing identities so opening and closing observations remain distinct.
    close_map = {f"{key}::closing": value for key, value in closing.items()}
    if mode == "opening":
        return opening, "Opening odds only; relative tolerance"
    if mode == "closing":
        return close_map, "Closing odds only; relative tolerance"
    if mode == "paired":
        # Keep only market selections for which both snapshots exist, and score both snapshots.
        shared = set(opening) & set(closing)
        paired = {key: opening[key] for key in shared}
        paired.update({f"{key}::closing": closing[key] for key in shared})
        return paired, "Paired opening+closing; both snapshots required"
    if mode == "exact":
        combined = dict(opening)
        combined.update(close_map)
        return combined, "Exact odds only; zero difference, tolerance ignored"
    combined = dict(opening)
    combined.update(close_map)
    return combined, "All available opening+closing observations; relative tolerance"

def main():
    opening, closing = target_snapshots()
    history, stats = backend.historical_market_index()
    modes = ["opening", "closing", "paired", "exact", "all"]
    labels = {
        "opening": "Açılış oranları",
        "closing": "Kapanış oranları",
        "paired": "Açılış + kapanış (eşleşik çift)",
        "exact": "Tam oran (birebir)",
        "all": "Tüm mevcut oranlar (açılış + kapanış)",
    }
    results = []
    for mode in modes:
        current, description = select_mode(mode, opening, closing)
        total = len(current)
        for tolerance_pct in range(1, 6):
            for reference_pct in range(1, 6):
                min_common = max(1, math.ceil(total * reference_pct / 100.0))
                candidates = []
                for entry in history:
                    if str(entry.get("event_id")) == EVENT_ID:
                        continue
                    if entry.get("home_score") is None or entry.get("away_score") is None:
                        continue
                    common = exact = within = 0
                    old = entry["markets"]
                    for identity, item in current.items():
                        previous = old.get(identity)
                        if previous is None:
                            continue
                        try:
                            ref_price, old_price = float(item["price"]), float(previous["price"])
                        except (TypeError, ValueError, KeyError):
                            continue
                        if ref_price <= 0:
                            continue
                        common += 1
                        is_exact = abs(old_price - ref_price) < 1e-12
                        exact += int(is_exact)
                        if mode == "exact":
                            within += int(is_exact)
                        else:
                            within += int(abs(old_price / ref_price - 1.0) <= tolerance_pct / 100.0)
                    if common < min_common:
                        continue
                    candidates.append({
                        "match_pct": within / common * 100.0,
                        "exact": exact, "within": within, "common": common,
                        "coverage_pct": common / total * 100.0, "entry": entry,
                    })
                candidates.sort(key=lambda c: (
                    c["match_pct"], c["within"], c["exact"],
                    c["coverage_pct"], str(c["entry"].get("date") or "")
                ), reverse=True)
                top = []
                for rank, c in enumerate(candidates[:2], 1):
                    e = c["entry"]
                    top.append({
                        "rank": rank, "predicted_score": score_text(e),
                        "match_pct": round(c["match_pct"], 3),
                        "coverage_pct": round(c["coverage_pct"], 3),
                        "within_tolerance": c["within"], "exact_odds": c["exact"],
                        "common_markets": c["common"], "event_id": e.get("event_id"),
                        "home_team": e.get("home_team"), "away_team": e.get("away_team"),
                        "date": e.get("date"), "league": e.get("league"),
                    })
                results.append({
                    "mode": mode, "mode_label": labels[mode], "mode_definition": description,
                    "tolerance_pct": tolerance_pct, "reference_pct": reference_pct,
                    "target_market_count": total, "minimum_common_markets": min_common,
                    "candidate_count": len(candidates), "top_2": top,
                })
    payload = {
        "fixture": f"{HOME} - {AWAY}", "event_id": EVENT_ID, "actual_score": ACTUAL_SCORE,
        "opening_target_markets": len(opening), "closing_target_markets": len(closing),
        "archive_index_stats": stats, "test_count": len(results),
        "method": "5 modes x 5 tolerance levels x 5 reference coverage levels = 125 runs. Reference is minimum shared-market coverage. Tolerance is relative price difference. Exact mode requires price equality and intentionally ignores tolerance.",
        "mode_definitions": labels, "results": results,
    }
    out = ROOT / "liverpool_score_grid_125_results.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"Saved: {out}")

if __name__ == "__main__":
    main()
