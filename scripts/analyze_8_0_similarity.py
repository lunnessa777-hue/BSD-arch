#!/usr/bin/env python3
"""Offline odds similarity study for Fenerbahce 8-0 Eyupspor. No API calls."""
from __future__ import annotations
import argparse, csv, json, math, os
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["BSD_API_DISABLED"] = "1"
os.environ["BSD_ARCHIVE_DIR"] = "data/football"
import app as backend

TARGET_ID = "216000"
ALLOWED = {(8, 0), (7, 0), (8, 1), (7, 1)}
MIN_COVERAGE = 0.50
TOLS = (0.001, 0.0025, 0.005, 0.0075, 0.01, 0.015, 0.0175, 0.02, 0.025, 0.03, 0.05, 0.075, 0.10)
METHODS = ("raw_relative", "family_relative", "family_js", "family_js_penalty")
OUT = Path("analysis-results/fenerbahce-8-0")

def dt(v):
    if not v: return None
    try: x = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except (TypeError, ValueError): return None
    if x.tzinfo is None: x = x.replace(tzinfo=timezone.utc)
    return x.astimezone(timezone.utc)

def score(v):
    try:
        x = Decimal(str(v))
        return int(x) if x.is_finite() and x >= 0 and x == x.to_integral_value() else None
    except (InvalidOperation, TypeError, ValueError): return None

def odds(v):
    try:
        x = Decimal(str(v).strip().replace(",", "."))
        return x.quantize(Decimal("0.001")) if x.is_finite() and x > 1 else None
    except (InvalidOperation, TypeError, ValueError): return None

def family(identity):
    try:
        p = json.loads(identity)
        if isinstance(p, list) and len(p) >= 5:
            return (str(p[0]).lower().strip(), str(p[1]).lower().strip(), str(p[2]).lower().strip()), f"{p[3]}|{p[4]}"
    except (TypeError, ValueError, json.JSONDecodeError): pass
    return ("unknown", "unknown", "unknown"), str(identity)

def js(p, q):
    sp, sq = sum(p), sum(q)
    if sp <= 0 or sq <= 0 or len(p) != len(q): return None
    p = [max(1e-15, x/sp) for x in p]; q = [max(1e-15, x/sq) for x in q]
    m = [(a+b)/2 for a,b in zip(p,q)]
    d = (sum(a*math.log(a/z) for a,z in zip(p,m)) + sum(b*math.log(b/z) for b,z in zip(q,m))) / (2*math.log(2))
    return math.sqrt(max(0.0,d))

def opening(markets):
    out = {}
    for k,v in (markets or {}).items():
        if k.endswith("::closing"): continue
        x = odds(v.get("price"))
        if x is not None: out[k] = x
    return out

def compare(ref, entry):
    old = opening(entry.get("markets")); total = len(ref)
    pairs = [(k,p,old[k]) for k,p in ref.items() if k in old]
    n = len(pairs)
    if n < max(1, math.ceil(total*MIN_COVERAGE)): return None
    errs = [abs(float(b/a)-1.0) for _,a,b in pairs]
    exact = sum(a == b for _,a,b in pairs)
    rf, of = defaultdict(dict), defaultdict(dict)
    for k,v in ref.items():
        f,o = family(k); rf[f][o] = v
    for k,v in old.items():
        f,o = family(k); of[f][o] = v
    frel, fjs = [], []; hits = 0
    for f, ro in rf.items():
        shared = sorted(set(ro) & set(of.get(f,{})))
        if not shared: continue
        hits += 1
        frel.append(sum(abs(float(of[f][o]/ro[o])-1) for o in shared)/len(shared))
        if len(shared) >= 2:
            d = js([1/float(ro[o]) for o in shared], [1/float(of[f][o]) for o in shared])
            if d is not None: fjs.append(d)
    fc = hits/len(rf) if rf else 0
    jfc = len(fjs)/len(rf) if rf else 0
    cov = n/total
    mfr = sum(frel)/len(frel) if frel else float("inf")
    mfjs = sum(fjs)/len(fjs) if fjs else float("inf")
    se = sorted(errs)
    row = {
        "event_id":str(entry.get("event_id")), "date":entry.get("date"),
        "home_team":entry.get("home_team") or "", "away_team":entry.get("away_team") or "",
        "score":f"{entry.get('home_score')}-{entry.get('away_score')}", "league":entry.get("league") or "",
        "common":n, "target_markets":total, "coverage_pct":cov*100,
        "family_coverage_pct":fc*100, "js_family_coverage_pct":jfc*100, "exact":exact,
        "mean_relative_error":sum(errs)/n, "family_mean_relative_error":mfr,
        "family_js_distance":mfjs, "family_js_penalty_score":mfjs+0.10*(1-jfc)+0.05*(1-cov),
        "match_pct_at_1_75":sum(x<=0.0175 for x in errs)/n*100,
        "adjusted_pct_at_1_75":sum(x<=0.0175 for x in errs)/total*100,
        "tolerance_for_50pct_pct":se[math.ceil(n*0.50)-1]*100,
        "tolerance_for_70pct_pct":se[math.ceil(n*0.70)-1]*100,
    }
    for t in TOLS:
        matched=sum(x<=t for x in errs); tag=f"{t*100:.3f}".rstrip("0").rstrip(".").replace(".","p")
        row[f"match_pct_tol_{tag}"]=matched/n*100
        row[f"adjusted_pct_tol_{tag}"]=matched/total*100
    return row

def key(r,m):
    if m=="family_relative": return (r["family_mean_relative_error"],-r["family_coverage_pct"],-r["coverage_pct"],-r["exact"],-r["common"],str(r["date"] or ""))
    if m=="family_js": return (r["family_js_distance"],-r["js_family_coverage_pct"],-r["coverage_pct"],-r["exact"],-r["common"],str(r["date"] or ""))
    if m=="family_js_penalty": return (r["family_js_penalty_score"],-r["js_family_coverage_pct"],-r["coverage_pct"],-r["exact"],-r["common"],str(r["date"] or ""))
    return (r["mean_relative_error"],-r["coverage_pct"],-r["exact"],-r["common"],str(r["date"] or ""))

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--target-event-id",default=TARGET_ID); args=ap.parse_args()
    tid=str(args.target_event_id)
    history, stats=backend.historical_market_index()
    target=next((x for x in history if str(x.get("event_id"))==tid),None)
    if target is None: raise SystemExit(f"Target event {tid} not found in archive.")
    cutoff=dt(target.get("date"))
    if cutoff is None: raise SystemExit("Target kickoff timestamp missing or invalid.")
    if (score(target.get("home_score")),score(target.get("away_score"))) != (8,0): raise SystemExit("Target archive result is not 8-0.")
    target_raw=backend.get_archived_market_odds(tid,archive_type="historical")
    ref={k:odds(v.get("price")) for k,v in target_raw.items() if odds(v.get("price")) is not None}
    if not ref: raise SystemExit("No target opening consensus markets found.")
    cohort=[]
    for e in history:
        if str(e.get("event_id"))==tid: continue
        when=dt(e.get("date")); hs,aws=score(e.get("home_score")),score(e.get("away_score"))
        status=str(e.get("status") or "").lower().strip()
        if when is None or when>=cutoff or status not in {"finished","complete","completed","ended","ft","full_time"}: continue
        if (hs,aws) not in ALLOWED or not opening(e.get("markets")): continue
        item=dict(e); item["home_score"],item["away_score"]=hs,aws
        row=compare(ref,item)
        if row: cohort.append(row)
    if not cohort: raise SystemExit("No prior score-cohort matches passed the 50% market-coverage threshold.")
    ranked={m:sorted(cohort,key=lambda r:key(r,m)) for m in METHODS}
    OUT.mkdir(parents=True,exist_ok=True)
    records=[{"formula":m,"rank":i,**r} for m in METHODS for i,r in enumerate(ranked[m],1)]
    with (OUT/"all_formula_rankings.csv").open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0])); w.writeheader(); w.writerows(records)
    summary={
        "target":{"event_id":tid,"date":target.get("date"),"home_team":target.get("home_team"),"away_team":target.get("away_team"),"score":"8-0","league":target.get("league"),"opening_consensus_selections":len(ref)},
        "cohort":{"oriented_scores":["8-0","7-0","8-1","7-1"],"eligible_matches_after_coverage_filter":len(cohort),"minimum_selection_coverage_pct":50},
        "archive_index_stats":stats,"tolerance_grid_pct":[round(t*100,4) for t in TOLS],
        "tolerance_definition":"Smallest relative odds tolerance required for at least 50% / 70% of common selections to be within tolerance. Tolerance does not change ranking.",
        "ranking_definition":"Scores define the comparison cohort only. Formula rankings use opening odds only. Only completed matches strictly before target kickoff are included.",
        "price_basis":"Consensus opening_decimal_odds; decimal odds rounded to 0.001.",
        "top10_by_formula":{m:ranked[m][:10] for m in METHODS}
    }
    (OUT/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=[
        "# Fenerbahçe 8-0 Eyüpspor — arşiv oran benzerliği","",
        f"- Hedef: {target.get('home_team')} – {target.get('away_team')} | {target.get('date')} | 8-0",
        f"- Hedef açılış consensus seçimi: {len(ref)}",
        "- Skor kohortu (ev sahibi-deplasman sırası): 8-0, 7-0, 8-1, 7-1",
        f"- Tarih ve en az %50 pazar kapsaması filtresini geçen maç: {len(cohort)}",
        "- Yalnızca hedef başlama saatinden önce oynanmış ve tamamlanmış maçlar dahil edildi.",
        "- Sıralama yalnızca açılış consensus oranlarıyla yapıldı; geçmiş skorlar sıralama girdisi değildir.",
        "- Tolerans sıralamayı değiştirmez. %50 ve %70 ortak seçim kapsaması için gereken en küçük tolerans ayrıca hesaplandı.",
        "",
    ]
    for m in METHODS:
        lines += [f"## {m} — en yakın 10", "",
        "| # | Geçmiş maç | Tarih | Skor | Formül uzaklığı | Eşleşme % (1,75) | Pazar kapsama % | Düzeltilmiş eşleşme % | Ortak seçim | %50 toleransı | %70 toleransı |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for i,r in enumerate(ranked[m][:10],1):
            d=r["mean_relative_error"]*100 if m=="raw_relative" else r["family_mean_relative_error"]*100 if m=="family_relative" else r["family_js_distance"] if m=="family_js" else r["family_js_penalty_score"]
            ds=f"{d:.3f}%" if m in ("raw_relative","family_relative") else f"{d:.6f}"
            lines.append(f"| {i} | {r['home_team']} – {r['away_team']} | {r['date']} | {r['score']} | {ds} | {r['match_pct_at_1_75']:.2f}% | {r['coverage_pct']:.2f}% | {r['adjusted_pct_at_1_75']:.2f}% | {r['common']}/{r['target_markets']} | {r['tolerance_for_50pct_pct']:.3f}% | {r['tolerance_for_70pct_pct']:.3f}% |")
        lines.append("")
    lines += [
        "## Tolerans taraması","",
        "all_formula_rankings.csv dosyası dört formülün tüm adaylarını ve %0,1–%10 aralığındaki tolerans eşleşme yüzdelerini içerir.","",
        "## Formüller","",
        "- raw_relative: ortak seçimlerde ortalama mutlak göreli oran farkı.",
        "- family_relative: market + period + line ailelerine eşit ağırlık veren göreli fark.",
        "- family_js: ortak sonuçların normalize ters-oran vektörleri arasında Jensen–Shannon uzaklığı.",
        "- family_js_penalty: family JS + eksik JS aile kapsaması için 0,10 ve eksik seçim kapsaması için 0,05 ceza.","",
        "Bu tek maçlık ve önceden seçilmiş skor kohortlu keşifsel çalışmadır; genellenebilir tahmin başarısını kanıtlamaz."
    ]
    (OUT/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(f"Target opening selections: {len(ref)}")
    print(f"Eligible prior score-cohort matches: {len(cohort)}")
    for m in METHODS:
        r=ranked[m][0]
        print(f"{m}: {r['home_team']} - {r['away_team']} {r['score']} | {r['date']} | tol50={r['tolerance_for_50pct_pct']:.3f}%")
    print(f"Output: {OUT}")

if __name__=="__main__": main()
