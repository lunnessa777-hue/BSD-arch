from __future__ import annotations

import hmac
import os
from pathlib import Path
from datetime import date, datetime

import streamlit as st

st.set_page_config(
    page_title="BSD Analytics · Historical Match Finder",
    page_icon="⌁",
    layout="wide",
    initial_sidebar_state="expanded",
)

def read_secret(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value:
        return value.strip()
    try:
        value = st.secrets.get(name, default)
        return str(value).strip() if value is not None else default
    except Exception:
        return default

APP_PASSWORD = read_secret("BSD_APP_PASSWORD")
ARCHIVE_DIR = read_secret("BSD_ARCHIVE_DIR", "data/football")
# Streamlit 3 is an archive-only viewer. BSD API collection runs separately
# through the scheduled GitHub Actions archive workflow.
os.environ["BSD_API_DISABLED"] = "1"
os.environ["BSD_ARCHIVE_DIR"] = ARCHIVE_DIR

import app as backend  # noqa: E402
import importlib  # noqa: E402

# Streamlit can keep an older copy of an imported module in memory after a deploy.
if not hasattr(backend, "league_diagnostics"):
    try:
        backend = importlib.reload(backend)
    except Exception:
        pass


st.markdown("""
<style>
:root { color-scheme: light; }
.stApp { background: #f3f6fa; color: #17263b; }
[data-testid="stHeader"] { background: rgba(243,246,250,.96); }
.block-container { max-width: 1440px; padding-top: 2.1rem; padding-bottom: 3rem; }
[data-testid="stSidebar"] { background: #14243a; border-right: 1px solid #263b55; }
[data-testid="stSidebar"] * { color: #f4f7fb !important; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] .stCaption { color: #d2dce8 !important; }
.stApp, .stApp p, .stApp label, .stApp li,
.stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stMarkdownContainer"] * { color: #17263b; }
h1,h2,h3,h4 { color: #14243a !important; }
h1 { font-weight: 750; letter-spacing: -.035em; }
h2,h3,h4 { font-weight: 700; }
.stCaption, [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: #52647a !important; }
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] * { color: #263b55 !important; font-weight: 650 !important; }
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input, [data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stMultiSelect"] [data-baseweb="select"] > div {
  background: #ffffff !important; color: #17263b !important;
  border: 1px solid #aab8c9 !important; border-radius: 8px !important;
}
input::placeholder { color: #66788e !important; opacity: 1 !important; }
[data-baseweb="popover"], [data-baseweb="menu"], [role="listbox"] {
  background: #ffffff !important; color: #17263b !important;
}
[role="option"], [role="option"] * { color: #17263b !important; }
[data-testid="stVerticalBlockBorderWrapper"] {
  background: #ffffff; border: 1px solid #d3dce7; border-radius: 12px;
  box-shadow: 0 5px 18px rgba(24,45,72,.055);
}
div[data-testid="stMetric"] { background: #ffffff; border: 1px solid #d3dce7; padding: 17px; border-radius: 10px; }
div[data-testid="stMetricLabel"], div[data-testid="stMetricLabel"] * { color: #52647a !important; }
div[data-testid="stMetricValue"], div[data-testid="stMetricValue"] * { color: #087f70 !important; font-weight: 750; }
.stButton > button, .stFormSubmitButton > button {
  border-radius: 8px; font-weight: 750; min-height: 2.8rem;
  border: 1px solid #9aabba; color: #17263b; background: #ffffff;
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
  background: #087f70 !important; color: #ffffff !important; border-color: #087f70 !important;
}
.stButton > button:hover, .stFormSubmitButton > button:hover { border-color: #087f70 !important; color: #075f55 !important; }
[data-testid="stSidebar"] .stButton > button { background: #ffffff !important; color: #14243a !important; border-color: #d3dce7 !important; }
[data-testid="stSidebar"] .stButton > button:hover { background: #e5f5f0 !important; color: #075f55 !important; }
[data-testid="stSelectbox"] [data-baseweb="select"] *,
[data-testid="stMultiSelect"] [data-baseweb="select"] * { color: #17263b !important; }
[data-testid="stAlert"] p, [data-testid="stAlert"] div { color: #17263b !important; }
[data-testid="stDataFrame"] *, [data-testid="stTable"] * { color: #17263b; }
[data-testid="stDataFrame"], [data-testid="stTable"] { border: 1px solid #d3dce7; border-radius: 8px; overflow: hidden; }
[data-testid="stAlert"] { border-radius: 9px; }
hr { border-color: #d3dce7 !important; }
.login-card { max-width: 440px; margin: 12vh auto 0 auto; padding: 2rem; background: #ffffff; color: #17263b; border: 1px solid #d3dce7; border-radius: 14px; box-shadow: 0 12px 34px rgba(24,45,72,.09); }
</style>
""", unsafe_allow_html=True)

def match_date(value):
    """Convert BSD ISO timestamps to dates for the result filters."""
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def login_screen() -> None:
    st.markdown('<div class="login-card">', unsafe_allow_html=True)
    st.markdown("## ⌁ BSD ANALYTICS")
    st.caption("FOOTBALL INTELLIGENCE · PRIVATE WORKSPACE")
    st.markdown("### Güvenli giriş")
    st.write("Uygulamaya devam etmek için şifreni gir.")
    with st.form("login_form"):
        password = st.text_input("UYGULAMA ŞİFRESİ", type="password")
        submitted = st.form_submit_button("GİRİŞ YAP", use_container_width=True)
    if submitted:
        if APP_PASSWORD and hmac.compare_digest(password.encode(), APP_PASSWORD.encode()):
            st.session_state["authenticated"] = True
            st.rerun()
        st.error("Şifre hatalı.")
    st.markdown("</div>", unsafe_allow_html=True)

# TEMPORARY: app password gate disabled for troubleshooting.
# Re-enable the BSD_APP_PASSWORD login block after debugging.

_LEAGUE_KEYS = (
    "league", "league_name", "leagueName", "tournament", "tournament_name",
    "competition", "competition_name", "unique_tournament", "category",
)


def _league_text(value):
    if isinstance(value, dict):
        for key in ("name", "title", "league_name", "short_name", "slug"):
            text = _league_text(value.get(key))
            if text:
                return text
        return ""
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() in ("none", "nan", "null", "-", "—") else text


def _league_label(item):
    """Read the league name from several possible data shapes (str, dict, alternative keys)."""
    if not isinstance(item, dict):
        return ""
    for key in _LEAGUE_KEYS:
        text = _league_text(item.get(key))
        if text:
            return text
    return ""


with st.sidebar:
    st.markdown("## ⌁ BSD ANALYTICS")
    st.caption("FOOTBALL INTELLIGENCE")
    st.divider()
    st.markdown("**WORKSPACE**")
    st.markdown("⌕ Historical Match Finder")
    st.markdown('<a href="#multi-market-similarity" style="display:block;padding:0.55rem 0.65rem;border-radius:0.5rem;text-decoration:none;background:rgba(128,128,128,0.12);font-weight:600;">▦ Multi-market Similarity ↘</a>', unsafe_allow_html=True)
    st.divider()
    st.caption("PRIVATE DATA WORKSPACE")
    if st.button("ÇIKIŞ", use_container_width=True):
        st.session_state.clear()
        st.rerun()

st.markdown('<div id="multi-market-similarity"></div>', unsafe_allow_html=True)
st.markdown("### MATCH RESEARCH / ODDS COMPARISON")
st.markdown("#### Multi-market Similarity")
st.caption("Bir maç seçtikten sonra mevcut tüm pazar oranlarını geçmiş maçların açılış oranlarıyla birlikte karşılaştırabilir, benzerlik sırasına göre sonuçları görebilirsin. Önce aşağıdan ev sahibi ve deplasman takımlarını arat.")
st.title("Historical Match Finder")
st.caption("Bir maçı seç, mevcut tüm consensus pazarlarını geçmiş maçların açılış oranlarıyla karşılaştır ve benzerlik yüzdesine göre sırala.")

with st.container(border=True):
    st.markdown("#### 01 · Karşılaştırılacak maç")
    left, right = st.columns(2)
    team_catalog = backend.archived_team_names()
    with left:
        home_name = st.text_input("EV SAHİBİ TAKIM", value="Sporting CP", placeholder="Örn. Arsenal", key="home_team")
        home_q = backend.norm_name(home_name)
        home_options = [name for name in team_catalog if home_q and home_q in backend.norm_name(name)][:12]
        if home_options:
            home_pick = st.selectbox("Ev sahibi takım önerileri", ["— Yazdığım adı kullan —"] + home_options, key="home_team_suggestion")
            if home_pick != "— Yazdığım adı kullan —":
                home_name = home_pick
    with right:
        away_name = st.text_input("DEPLASMAN TAKIMI", value="Manchester United", placeholder="Örn. Chelsea", key="away_team")
        away_q = backend.norm_name(away_name)
        away_options = [name for name in team_catalog if away_q and away_q in backend.norm_name(name)][:12]
        if away_options:
            away_pick = st.selectbox("Deplasman takım önerileri", ["— Yazdığım adı kullan —"] + away_options, key="away_team_suggestion")
            if away_pick != "— Yazdığım adı kullan —":
                away_name = away_pick
    find_clicked = st.button("MAÇLARI BUL  →", type="primary", use_container_width=True)

if find_clicked:
    if len(home_name.strip()) < 2 or len(away_name.strip()) < 2:
        st.error("Ev sahibi ve deplasman takım adlarını gir.")
    else:
        with st.spinner("GitHub arşivindeki yaklaşan ve geçmiş maçlar aranıyor..."):
            try:
                found_fixtures = backend.find_archived_fixtures(home_name.strip(), away_name.strip())
                st.session_state["fixtures"] = found_fixtures
                st.session_state["fixture_search_done"] = True
                st.session_state.pop("selected_fixture_id", None)
                st.session_state.pop("selected_fixture", None)
                st.session_state.pop("current_markets", None)
                st.session_state.pop("historical_results", None)
                st.session_state.pop("_market_table_reference_id", None)
                # If the entered home/away pair identifies exactly one fixture,
                # load its archived odds automatically; no second selection is needed.
                if len(found_fixtures) == 1:
                    only_fixture = found_fixtures[0]
                    only_markets = backend.get_archived_market_odds(
                        only_fixture["id"], only_fixture.get("archive_type", "upcoming")
                    )
                    st.session_state["selected_fixture_id"] = only_fixture["id"]
                    st.session_state["selected_fixture"] = only_fixture
                    st.session_state["current_markets"] = only_markets
            except backend.BSDAPIError as exc:
                st.error(str(exc))

fixtures = st.session_state.get("fixtures", [])
if st.session_state.get("fixture_search_done") and not fixtures:
    upcoming_file = backend.DATA_ROOT / "upcoming" / "events.json.gz"
    if not upcoming_file.exists():
        st.error("Yaklaşan maç arşivi henüz oluşturulmamış. GitHub Actions içindeki ‘Football archive’ iş akışını bir kez çalıştırıp tamamlanmasını bekleyin; ardından uygulamayı yeniden yükleyin.")
    else:
        snapshot = backend.read_gzip_json(upcoming_file)
        manifest = backend.read_gzip_json(backend.DATA_ROOT / "upcoming" / "manifest.json.gz") or {}
        count = len(snapshot) if isinstance(snapshot, list) else 0
        updated = manifest.get("retrieved_at_utc", "tarih bilgisi yok")
        st.warning(f"Yaklaşan arşivde {count:,} maç var (son güncelleme: {updated}); ancak eşleşme hem yaklaşan hem geçmiş maç arşivinde bulunamadı. Geçmiş arşiv kapsamı 28 Ekim 2026 tarihinden başlar.")
        if manifest.get("events_truncated_by_cap"):
            st.info(f"Not: API toplam {manifest.get('events_total_from_api', count):,} maç döndürdü; güvenlik sınırı nedeniyle yalnızca ilk {count:,} maç arşivlendi.")
if fixtures:
    st.markdown("#### 02 · Arşivde bulunan maç")
    selected_fixture = st.session_state.get("selected_fixture")
    current_markets_loaded = st.session_state.get("current_markets")
    auto_loaded = bool(
        len(fixtures) == 1
        and selected_fixture
        and str(selected_fixture.get("id")) == str(fixtures[0].get("id"))
        and current_markets_loaded is not None
    )
    if auto_loaded:
        st.success(
            f"Tek maç bulundu ve oranları otomatik yüklendi: "
            f"{selected_fixture['home_team']} – {selected_fixture['away_team']} "
            f"· {selected_fixture.get('date') or 'Tarih belirtilmemiş'}"
        )
    else:
        _fixture_leagues = sorted(
            {_league_label(item) for item in fixtures if _league_label(item)}, key=str.casefold
        )
        visible_fixtures = fixtures
        if len(_fixture_leagues) > 1:
            _fixture_league_pick = st.multiselect(
                "Lig filtresi (boş = tümü)",
                _fixture_leagues,
                key=f"fixture_league_filter_{hash(tuple(_fixture_leagues))}",
            )
            if _fixture_league_pick:
                visible_fixtures = [item for item in fixtures if _league_label(item) in _fixture_league_pick]
        options = {
            f"{item['home_team']} – {item['away_team']}  |  {item.get('date') or 'Tarih belirtilmemiş'}  |  {_league_label(item) or 'Lig belirtilmemiş'}  |  ID: {item['id']}": item
            for item in visible_fixtures
        }
        if not options:
            st.info("Seçilen lig(ler)de maç bulunamadı.")
        else:
            labels = list(options)
            selected_label = st.selectbox("Bulunan karşılaşmalar", labels)
            selected = options[selected_label]
            if st.button("MAÇI SEÇ VE ORANLARI GETİR", type="primary"):
                with st.spinner("GitHub arşivindeki consensus oranları okunuyor..."):
                    try:
                        markets = backend.get_archived_market_odds(selected["id"], selected.get("archive_type", "upcoming"))
                        st.session_state["selected_fixture_id"] = selected["id"]
                        st.session_state["selected_fixture"] = selected
                        st.session_state["current_markets"] = markets
                        st.session_state.pop("historical_results", None)
                    except backend.BSDAPIError as exc:
                        st.error(str(exc))


# ──────────────────────────────────────────────────────────────
# BCSS-V3 · TÜM AÇILIŞ PAZARLARI ZORUNLU
# Referans ve her aday maç: tüm opening selection identity'leri kullanılır.
# Pazar eleme / core-only filtre YOK.
# ──────────────────────────────────────────────────────────────

from collections import defaultdict
from decimal import Decimal, InvalidOperation
from math import ceil, exp, log, sqrt
from datetime import datetime, timezone
import json

BCSS_TAU = 0.10
BCSS_GAMMA = 1.15
BCSS_MIN_SELECTION_COVERAGE = 0.25   # |C|/|R| — tüm açılışlar üzerinden
BCSS_MIN_COMMON_ABS = 8              # en az bu kadar ortak açılış seçimi
BCSS_TOP_K_DEFAULT = 50

def _odds_decimal(price):
    try:
        number = Decimal(str(price).strip().replace(",", "."))
        if not number.is_finite() or number <= 1:
            return None
        return float(number.quantize(Decimal("0.001")))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _parse_dt(value):
    if value in (None, ""):
        return None
    try:
        parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _is_opening_identity(identity: str, item=None) -> bool:
    """Kapanış kayıtlarını hariç tut; geri kalan tüm açılış seçimleri dahil."""
    s = str(identity)
    if s.endswith("::closing"):
        return False
    if isinstance(item, dict):
        pt = str(item.get("price_type") or item.get("type") or "").lower()
        if pt == "closing":
            return False
    return True


def _prediction_market_family(identity):
    try:
        parts = json.loads(identity if not str(identity).endswith("::closing") else str(identity)[:-len("::closing")])
        if isinstance(parts, list) and len(parts) >= 5:
            family = (
                str(parts[0]).strip().lower(),
                str(parts[1]).strip().lower(),
                str(parts[2]).strip().lower(),
            )
            outcome = f"{parts[3]}|{parts[4]}"
            return family, outcome
    except (TypeError, ValueError, json.JSONDecodeError):
        pass
    return ("unknown", "unknown", "unknown"), str(identity)


def _js_distance(p, q):
    p_sum, q_sum = sum(p), sum(q)
    if p_sum <= 0 or q_sum <= 0 or len(p) != len(q) or len(p) < 2:
        return None
    eps = 1e-15
    p = [max(eps, v / p_sum) for v in p]
    q = [max(eps, v / q_sum) for v in q]
    middle = [(a + b) / 2 for a, b in zip(p, q)]
    divergence = (
        sum(a * log(a / m) for a, m in zip(p, middle))
        + sum(b * log(b / m) for b, m in zip(q, middle))
    ) / (2 * log(2))
    return sqrt(max(0.0, min(1.0, divergence)))


def _soft_q(ref_price, hist_price, tau=BCSS_TAU):
    rel = abs(hist_price - ref_price) / ref_price
    return exp(-rel / max(tau, 1e-6))


def _extract_opening_prices(markets):
    """TÜM açılış seçimleri: identity -> float price. Eleme yok."""
    out = {}
    for identity, item in (markets or {}).items():
        if not _is_opening_identity(identity, item):
            continue
        if isinstance(item, dict):
            price = _odds_decimal(item.get("price"))
        else:
            price = _odds_decimal(item)
        if price is None:
            continue
        out[str(identity)] = price
    return out


def _bcss_v3_pair(reference_prices, candidate_prices):
    """
    İki açılış profili arasında tüm metrikler + BCSS.
    reference_prices / candidate_prices: dict[identity]=float
    Eşit seçim ağırlığı (tüm açılışlar).
    """
    R = reference_prices
    H = candidate_prices
    common_ids = [i for i in R if i in H]
    ref_n = len(R)
    common_n = len(common_ids)
    if ref_n == 0 or common_n == 0:
        return None

    # Seçim kapsama (tüm açılışlar, eşit ağırlık)
    sel_cov = common_n / ref_n

    # Tolerans kalitesi — tüm ortak açılış seçimleri
    q_vals = [_soft_q(R[i], H[i]) for i in common_ids]
    q_tol = (sum(q_vals) / len(q_vals)) ** 1.25

    # Aile yapıları (tüm ortak + referans)
    ref_families = defaultdict(dict)
    cand_families = defaultdict(dict)
    for identity, price in R.items():
        fam, outcome = _prediction_market_family(identity)
        ref_families[fam][outcome] = price
    for identity, price in H.items():
        fam, outcome = _prediction_market_family(identity)
        cand_families[fam][outcome] = price

    ref_fam_n = len(ref_families)
    common_fams = []
    js_distances = []
    tv_sims = []
    for fam, ref_out in ref_families.items():
        cand_out = cand_families.get(fam)
        if not cand_out:
            continue
        shared = sorted(set(ref_out) & set(cand_out))
        if not shared:
            continue
        common_fams.append(fam)
        if len(shared) >= 2:
            p = [1.0 / float(ref_out[o]) for o in shared]
            q = [1.0 / float(cand_out[o]) for o in shared]
            djs = _js_distance(p, q)
            if djs is not None:
                js_distances.append(djs)
            p_sum, q_sum = sum(p), sum(q)
            if p_sum > 0 and q_sum > 0:
                pn = [x / p_sum for x in p]
                qn = [x / q_sum for x in q]
                tv = 0.5 * sum(abs(a - b) for a, b in zip(pn, qn))
                tv_sims.append(1.0 - tv)

    fam_cov = len(common_fams) / ref_fam_n if ref_fam_n else 0.0
    # JS-uygun referans aileleri
    js_eligible = sum(1 for outcomes in ref_families.values() if len(outcomes) >= 2)
    js_cov = (len(js_distances) / js_eligible) if js_eligible else 0.0
    d_js = (sum(js_distances) / len(js_distances)) if js_distances else 1.0
    sim_tv = (sum(tv_sims) / len(tv_sims)) if tv_sims else 0.0
    sim_prof = (1.0 - d_js) * sqrt(max(0.0, js_cov))
    mkt_cov = 0.60 * fam_cov + 0.40 * sel_cov
    c_eff = (fam_cov ** 0.55) * (sel_cov ** 0.45)
    bcss = ((1.0 - d_js) ** BCSS_GAMMA) * c_eff * q_tol

    return {
        "bcss": bcss,
        "d_js": d_js,
        "c_eff": c_eff,
        "q_tol": q_tol,
        "family_coverage": fam_cov * 100.0,
        "selection_coverage": sel_cov * 100.0,
        "market_coverage": mkt_cov * 100.0,
        "profile_similarity": sim_prof * 100.0,
        "tv_similarity": sim_tv * 100.0,
        "prob_diff": (1.0 - sim_prof) * 100.0,
        "common_markets": common_n,
        "reference_markets": ref_n,
        "compared_families": len(common_fams),
        "js_family_coverage": js_cov * 100.0,
    }


def _predict_scores_bcss(current_markets, exclude_event_id=None, target_date=None, top_k=None):
    """TÜM açılış pazarlarıyla BCSS-V3 sıralaması."""
    cutoff = _parse_dt(target_date)
    if cutoff is None:
        return []

    reference = _extract_opening_prices(current_markets)
    if not reference:
        return []

    min_common = max(BCSS_MIN_COMMON_ABS, ceil(len(reference) * BCSS_MIN_SELECTION_COVERAGE))
    history, _stats = backend.historical_market_index()
    candidates = []

    for entry in history:
        if exclude_event_id is not None and str(entry.get("event_id")) == str(exclude_event_id):
            continue
        cdate = _parse_dt(entry.get("date"))
        if cdate is None or cdate >= cutoff:
            continue
        if entry.get("home_score") is None or entry.get("away_score") is None:
            continue

        cand_prices = _extract_opening_prices(entry.get("markets") or {})
        if not cand_prices:
            continue
        metrics = _bcss_v3_pair(reference, cand_prices)
        if metrics is None:
            continue
        if metrics["common_markets"] < min_common:
            continue

        candidates.append({
            **metrics,
            "entry": entry,
        })

    candidates.sort(
        key=lambda c: (c["bcss"], str(c["entry"].get("date") or "")),
        reverse=True,
    )
    if top_k is not None:
        return candidates[:top_k]
    return candidates


def _score_confidence_rows(candidates, k=BCSS_TOP_K_DEFAULT):
    """BCSS-ağırlıklı örneklem payı + güven skoru."""
    pool = candidates[:k]
    if not pool:
        return [], None

    from math import exp as _exp

    groups = defaultdict(list)
    for c in pool:
        e = c["entry"]
        try:
            hs = int(float(e.get("home_score")))
            aws = int(float(e.get("away_score")))
            key = f"{hs}-{aws}"
        except (TypeError, ValueError):
            continue
        groups[key].append(c)

    total_w = sum(c["bcss"] for c in pool) or 1e-12
    N = len(pool)
    sample_factor = 1.0 - _exp(-N / 35.0)

    rows = []
    for score, grp in groups.items():
        w = sum(c["bcss"] for c in grp)
        share = w / total_w
        mean_b = w / len(grp)
        # stabilite: BCSS varyasyon katsayısı
        if len(grp) > 1:
            var = sum((c["bcss"] - mean_b) ** 2 for c in grp) / len(grp)
            cv = sqrt(var) / mean_b if mean_b > 1e-12 else 9.0
        else:
            cv = 1.0
        stab = 1.0 / (1.0 + cv)
        conf = share * mean_b * stab * sample_factor
        rows.append({
            "Skor": score,
            "Örneklem payı %": share * 100.0,
            "Ort. BCSS": mean_b,
            "Güven skoru": conf,
            "Adet": len(grp),
        })
    rows.sort(key=lambda r: r["Güven skoru"], reverse=True)
    best = rows[0] if rows else None
    return rows, best


current_markets = st.session_state.get("current_markets")
selected_fixture = st.session_state.get("selected_fixture")

if current_markets is not None and selected_fixture:
    with st.container(border=True):
        st.markdown("#### 03 · Maçın mevcut pazarları")
        st.write(f"**{selected_fixture['home_team']} – {selected_fixture['away_team']}**")
        st.caption(
            f"{selected_fixture.get('date') or ''} · {_league_label(selected_fixture)} · "
            f"{'Geçmiş arşiv / açılış oranları' if selected_fixture.get('archive_type') == 'historical' else 'Yaklaşan maç arşivi / güncel oranlar'}"
        )

        opening_only = _extract_opening_prices(current_markets)
        current_rows = []
        for identity, item in current_markets.items():
            if not _is_opening_identity(identity, item):
                continue
            if not isinstance(item, dict):
                continue
            current_rows.append({
                "Pazar": item.get("market"),
                "Periyot": item.get("period"),
                "Çizgi": item.get("line") if item.get("line") is not None else "—",
                "Seçim": item.get("outcome"),
                "Açılış oranı": round(float(item.get("price")), 3) if _odds_decimal(item.get("price")) else "—",
            })

        st.info(
            f"Karşılaştırmada **tüm açılış pazarları** kullanılıyor: "
            f"**{len(opening_only)}** seçim · kapanış oranları hariç · pazar elemesi yok."
        )
        with st.expander(f"Tüm açılış pazar oranları · {len(current_rows)} kayıt", expanded=False):
            if current_rows:
                st.dataframe(current_rows, use_container_width=True, hide_index=True)
                st.caption("Kaynak: BSD consensus açılış. Her satır bir pazar + seçim + çizgi/periyot kombinasyonudur.")
            else:
                st.warning("Bu maç için arşivde açılış pazar oranı bulunamadı.")

        st.markdown("##### Tahmin skor · BCSS-V3 (tüm açılış pazarları)")
        st.caption(
            "BCSS = (1 − JS)^γ × etkin kapsama × tolerans kalitesi. "
            "Referans ve her geçmiş maçta **tüm açılış seçimleri** karşılaştırılır. "
            "Skor yüzdesi BCSS-ağırlıklıdır; en yüksek güven skoru hedeflenir."
        )

        if opening_only:
            _market_fingerprint = tuple(sorted((i, f"{p:.3f}") for i, p in opening_only.items()))
            _predict_key = (
                str(selected_fixture.get("id")),
                _market_fingerprint,
                BCSS_TAU,
                BCSS_MIN_SELECTION_COVERAGE,
                BCSS_MIN_COMMON_ABS,
                str(selected_fixture.get("date") or ""),
                "bcss-v3-all-opening",
            )
            if st.session_state.get("prediction_cache_key") != _predict_key:
                with st.spinner("Tüm açılış pazarlarıyla tarihsel benzerlik hesaplanıyor..."):
                    _all_matches = _predict_scores_bcss(
                        current_markets,
                        exclude_event_id=selected_fixture.get("id"),
                        target_date=selected_fixture.get("date"),
                    )
                st.session_state["prediction_cache"] = _all_matches
                st.session_state["prediction_cache_key"] = _predict_key

            _all_matches = st.session_state.get("prediction_cache") or []

            _top_show = _all_matches[:8]
            if not _top_show:
                st.info(
                    "Yeterli ortak açılış pazarı olan, skoru bilinen geçmiş maç bulunamadı. "
                    f"Minimum ortak seçim eşiği: {max(BCSS_MIN_COMMON_ABS, ceil(len(opening_only) * BCSS_MIN_SELECTION_COVERAGE))}."
                )
            else:
                _rows = []
                for rank, cand in enumerate(_top_show, start=1):
                    e = cand["entry"]
                    try:
                        score_txt = f"{int(float(e.get('home_score')))}–{int(float(e.get('away_score')))}"
                    except (TypeError, ValueError):
                        score_txt = "—"
                    _rows.append({
                        "Sıra": rank,
                        "BCSS": f"{cand['bcss']:.4f}",
                        "Tahmin skor": score_txt,
                        "JS uzaklığı": f"{cand['d_js']:.4f}",
                        "Etkin kapsama": f"{cand['c_eff']:.3f}",
                        "Tolerans kalitesi": f"{cand['q_tol']:.3f}",
                        "Aile kapsama %": f"{cand['family_coverage']:.1f}%",
                        "Seçim kapsama %": f"{cand['selection_coverage']:.1f}%",
                        "Market kapsamı %": f"{cand['market_coverage']:.1f}%",
                        "Profil benzerliği %": f"{cand['profile_similarity']:.1f}%",
                        "TV benzerliği %": f"{cand['tv_similarity']:.1f}%",
                        "Olasılık farkı %": f"{cand['prob_diff']:.1f}%",
                        "Ortak market": cand["common_markets"],
                        "Referans market": cand["reference_markets"],
                        "Market ailesi": cand["compared_families"],
                        "Geçmiş karşılaşma": f"{e.get('home_team') or '—'} – {e.get('away_team') or '—'}",
                        "Tarih": e.get("date") or "—",
                        "Lig": _league_label(e) or "—",
                    })
                st.dataframe(_rows, use_container_width=True, hide_index=True)

                st.markdown("##### Skor dağılımı · örneklem payı · güven skoru")
                _k = st.selectbox(
                    "En yakın kaç maç (BCSS sırası)?",
                    [30, 40, 50, 75, 100],
                    index=2,
                    key="bcss_v3_top_k",
                )
                _dist, _best = _score_confidence_rows(_all_matches, k=_k)
                if not _dist:
                    st.info("Skor dağılımı için yeterli aday yok.")
                else:
                    st.success(
                        f"**En yüksek güvenli skor: {_best['Skor']}  ·  "
                        f"Güven {_best['Güven skoru']:.3f}  ·  "
                        f"Örneklem payı %{_best['Örneklem payı %']:.1f}  ·  "
                        f"Ort. BCSS {_best['Ort. BCSS']:.3f}  ·  "
                        f"{_best['Adet']}/{_k} maç**"
                    )
                    st.dataframe(
                        [
                            {
                                "Skor": r["Skor"],
                                "Örneklem payı %": f"{r['Örneklem payı %']:.1f}%",
                                "Ort. BCSS": f"{r['Ort. BCSS']:.4f}",
                                "Güven skoru": f"{r['Güven skoru']:.4f}",
                                "Adet": r["Adet"],
                            }
                            for r in _dist
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                    st.caption(
                        "Örneklem payı BCSS-ağırlıklıdır (ham frekans değil). "
                        "Güven = pay × ort.BCSS × stabilite × örneklem faktörü. "
                        f"Tüm hesaplar {len(opening_only)} referans açılış seçimi üzerinden."
                    )
        else:
            st.warning("Açılış pazar oranı bulunamadı; BCSS hesaplanamadı.")

        if st.button(
            "TÜM AÇILIŞ PAZARLARIYLA GEÇMİŞ MAÇLARI KARŞILAŞTIR  →",
            type="primary",
            use_container_width=True,
            disabled=not bool(opening_only),
        ):
            with st.spinner("Tüm açılış pazarları tarihsel açılış oranlarıyla karşılaştırılıyor..."):
                ranked, stats = backend.rank_historical_market_matches(current_markets)
                st.session_state["historical_results"] = ranked
                st.session_state["historical_stats"] = stats
                st.session_state["searched_market_count"] = len(opening_only)

def _score_result(home, away):
    """Return 1/X/2 for a score pair, or None when either score is missing."""
    try:
        home_goals, away_goals = int(home), int(away)
    except (TypeError, ValueError):
        return None
    if home_goals > away_goals:
        return "1"
    if home_goals < away_goals:
        return "2"
    return "X"


if "historical_results" in st.session_state:
    matches = st.session_state["historical_results"]
    stats = st.session_state.get("historical_stats", {})
    searched_count = st.session_state.get("searched_market_count", 0)
    with st.container(border=True):
        st.markdown("#### 04 · Benzerlik sırasına göre geçmiş maçlar")
        m1, m2, m3 = st.columns(3)
        m1.metric("Listelenen maç", len(matches))
        m2.metric("Karşılaştırılan seçim", searched_count)
        m3.metric("İndekslenen geçmiş maç", f"{stats.get('indexed', 0):,}")
        if matches:
            # Restore the historical-results home-team and date-range filters.
            home_teams = sorted({
                str(item.get("home_team")).strip()
                for item in matches
                if item.get("home_team")
            }, key=str.casefold)
            home_filter = st.selectbox(
                "Ev sahibi filtresi",
                ["Tüm ev sahipleri"] + home_teams,
                key="historical_results_home_filter",
            )

            historical_leagues = sorted(
                {_league_label(item) for item in matches if _league_label(item)}, key=str.casefold
            )
            league_filter = st.multiselect(
                "Lig filtresi (boş = tümü)",
                historical_leagues,
                key=f"historical_results_league_filter_{hash(tuple(historical_leagues))}",
            )

            match_dates = [
                match_date(item.get("date"))
                for item in matches
                if match_date(item.get("date")) is not None
            ]
            date_range = st.date_input(
                "Maç tarihi aralığı",
                value=(
                    min(match_dates) if match_dates else date.today(),
                    max(match_dates) if match_dates else date.today(),
                ),
                key="historical_results_date_range",
            )
            if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
                filter_start, filter_end = date_range
            elif isinstance(date_range, (tuple, list)) and len(date_range) == 1:
                filter_start = filter_end = date_range[0]
            else:
                filter_start = filter_end = date_range

            filtered_matches = []
            for item in matches:
                if home_filter != "Tüm ev sahipleri" and str(item.get("home_team") or "").strip() != home_filter:
                    continue
                if league_filter and _league_label(item) not in league_filter:
                    continue
                item_date = match_date(item.get("date"))
                if item_date is not None and (item_date < filter_start or item_date > filter_end):
                    continue
                if item_date is None and match_dates:
                    continue
                filtered_matches.append(item)

            st.caption(f"Filtre sonucu: {len(filtered_matches)} / {len(matches)} maç")
            table_rows = []
            for rank, item in enumerate(filtered_matches, start=1):
                table_rows.append({
                    "Sıra": rank,
                    "Benzerlik": f"{item['similarity_pct']:.1f}%",
                    "Eşleşen seçim": f"{item['matched_selections']}/{item['total_selections']}",
                    "Pazar kapsamı": f"{item['coverage_pct']:.1f}%",
                    "Tarih": item.get("date") or "—",
                    "Lig": _league_label(item) or "—",
                    "Ev sahibi": item.get("home_team") or "—",
                    "Deplasman": item.get("away_team") or "—",
                    "İY Skoru": (
                        f"{item.get('half_time_home_score')}–{item.get('half_time_away_score')}"
                        if item.get("half_time_home_score") is not None and item.get("half_time_away_score") is not None
                        else "—"
                    ),
                    "MS Skoru": (
                        f"{item.get('home_score')}–{item.get('away_score')}"
                        if item.get("home_score") is not None and item.get("away_score") is not None
                        else "—"
                    ),
                    "HT/FT": (
                        f"{_score_result(item.get('half_time_home_score'), item.get('half_time_away_score'))}/"
                        f"{_score_result(item.get('home_score'), item.get('away_score'))}"
                        if _score_result(item.get("half_time_home_score"), item.get("half_time_away_score"))
                        and _score_result(item.get("home_score"), item.get("away_score"))
                        else "—"
                    ),
                })
            st.dataframe(table_rows, use_container_width=True, hide_index=True)
        else:
            st.info("Arşivde karşılaştırılabilir geçmiş pazar oranı bulunamadı.")
        st.caption(
            f"Arşiv taraması: {stats.get('events_seen', 0):,} maç · "
            f"İndekse alınan: {stats.get('indexed', 0):,} maç · "
            f"Toplam açılış pazar seçimi: {stats.get('market_selections', 0):,}. "
            "Benzerlik; eşleşen seçimlerin oran farkı ve bulunmayan pazarların sıfır katkısı üzerinden hesaplanır."
        )



with st.container(border=True):
    st.markdown("#### 05 · Tüm açılış pazarları oran tablosu")
    st.caption(
        "Seçilen maçın **tüm açılış** market olasılık profili, arşivdeki tamamlanmış maçların "
        "açılış profilleriyle karşılaştırılır. Kapanış oranları bu bölümde kullanılmaz. "
        "Pazar elemesi yoktur; ortak identity’ler üzerinden V3 profil benzerliği hesaplanır."
    )
    with st.spinner("Arşivdeki market profilleri hazırlanıyor..."):
        market_matches, market_stats = backend.historical_market_index()

    if not market_matches:
        st.info("Açılış oranı bulunan geçmiş maç henüz indekslenmemiş.")
    else:
        import math as _math
        from collections import defaultdict as _dd

        def _market_column_label(identity, item=None):
            raw = str(identity)
            if raw.endswith("::closing"):
                raw = raw[: -len("::closing")]
            try:
                market, period, line, outcome, push = json.loads(raw)
            except (ValueError, TypeError):
                market, period, line, outcome, push = "Pazar", "", "", raw, ""
            parts = [str(market), str(period)]
            if line not in (None, ""):
                parts.append(f"Çizgi {line}")
            parts.extend([str(outcome), "Açılış"])
            return " | ".join(parts)

        def _js_similarity(prob_a, prob_b):
            outcomes = set(prob_a) | set(prob_b)
            midpoint = {
                o: (prob_a.get(o, 0.0) + prob_b.get(o, 0.0)) / 2.0 for o in outcomes
            }
            divergence = 0.0
            for o in outcomes:
                pa, pb, pm = prob_a.get(o, 0.0), prob_b.get(o, 0.0), midpoint[o]
                if pa > 0 and pm > 0:
                    divergence += 0.5 * pa * _math.log2(pa / pm)
                if pb > 0 and pm > 0:
                    divergence += 0.5 * pb * _math.log2(pb / pm)
            return 1.0 - _math.sqrt(max(0.0, min(1.0, divergence)))

        def _build_opening_profile(markets):
            """Tüm açılış pazarlarından normalize olasılık profili."""
            grouped = _dd(dict)
            for identity, item in (markets or {}).items():
                identity = str(identity)
                if identity.endswith("::closing"):
                    continue
                if isinstance(item, dict) and str(item.get("price_type") or "").lower() == "closing":
                    continue
                try:
                    parts = json.loads(identity)
                    if not isinstance(parts, list) or len(parts) != 5:
                        continue
                    market, period, line, outcome, push = parts
                    price = float(item.get("price") if isinstance(item, dict) else item)
                    if price <= 1 or price == float("inf"):
                        continue
                except (ValueError, TypeError, KeyError):
                    continue
                key = (str(market), str(period), str(line), str(push))
                grouped[key][str(outcome)] = price

            profile = {}
            for key, prices in grouped.items():
                if len(prices) < 2:
                    continue
                implied = {o: 1.0 / p for o, p in prices.items()}
                total = sum(implied.values())
                if total > 0:
                    profile[key] = {o: v / total for o, v in implied.items()}
            return profile

        reference_fixture_id = None
        reference_prices = {}
        if current_markets is not None and selected_fixture:
            reference_fixture_id = str(selected_fixture.get("id"))
            # Önce indeksten açılışları dene; yoksa current_markets'in tüm açılışları
            reference_match = next(
                (m for m in market_matches if str(m.get("event_id", "")) == reference_fixture_id),
                None,
            )
            if reference_match:
                reference_prices = {
                    str(i): v
                    for i, v in (reference_match.get("markets") or {}).items()
                    if not str(i).endswith("::closing")
                }
            if not reference_prices:
                reference_prices = {
                    str(i): ({**item, "price_type": "opening"} if isinstance(item, dict) else item)
                    for i, item in current_markets.items()
                    if _is_opening_identity(i, item)
                }

        comparison_rows = []
        if reference_prices:
            reference_profile = _build_opening_profile(reference_prices)
            reference_market_columns = {
                str(i): _market_column_label(i)
                for i in reference_prices
                if not str(i).endswith("::closing")
            }
            if not reference_profile:
                st.warning("Referans maçta normalize edilebilecek en az iki sonuçlu açılış marketi bulunamadı.")
            else:
                min_coverage = st.slider(
                    "Asgari ortak market kapsamı (tüm açılış aileleri)",
                    min_value=0.20, max_value=1.0, value=0.35, step=0.05,
                    format="%.0f%%",
                    key="market_profile_min_coverage_v3",
                )
                min_common = max(1, int(_math.ceil(len(reference_profile) * min_coverage)))
                st.caption(
                    f"Referans açılış profili: **{len(reference_profile)}** normalize aile · "
                    f"**{len(reference_market_columns)}** açılış seçim kolonu · "
                    f"min ortak aile: {min_common}."
                )

                for match in market_matches:
                    if str(match.get("event_id", "")) == reference_fixture_id:
                        continue
                    if match.get("home_score") is None or match.get("away_score") is None:
                        continue
                    cand_markets = {
                        str(i): v
                        for i, v in (match.get("markets") or {}).items()
                        if not str(i).endswith("::closing")
                    }
                    candidate_profile = _build_opening_profile(cand_markets)
                    common = [
                        key for key, ref in reference_profile.items()
                        if key in candidate_profile and set(ref) == set(candidate_profile[key])
                    ]
                    if len(common) < min_common:
                        continue

                    tv_sims = []
                    family_sims = _dd(list)
                    for key in common:
                        ref = reference_profile[key]
                        cand = candidate_profile[key]
                        tv = 0.5 * sum(abs(ref[o] - cand[o]) for o in ref)
                        tv_sims.append(1.0 - tv)
                        family_key = (key[0], key[1])
                        family_sims[family_key].append(_js_similarity(ref, cand))

                    fam_scores = [sum(v) / len(v) for v in family_sims.values()]
                    similarity = sum(fam_scores) / len(fam_scores) if fam_scores else 0.0
                    tv_similarity = sum(tv_sims) / len(tv_sims) if tv_sims else 0.0
                    coverage = len(common) / len(reference_profile)
                    ht_home = match.get("half_time_home_score")
                    ht_away = match.get("half_time_away_score")
                    comparison_rows.append({
                        "Tarih": match.get("date") or "—",
                        "Lig": match.get("league") or "—",
                        "Ev sahibi": match.get("home_team") or "—",
                        "Deplasman": match.get("away_team") or "—",
                        "İY Skoru": f"{ht_home}–{ht_away}" if ht_home is not None and ht_away is not None else "—",
                        "MS Skoru": f"{match.get('home_score')}–{match.get('away_score')}",
                        "Ortak market": len(common),
                        "Referans market": len(reference_profile),
                        "Market kapsamı %": coverage,
                        "Market ailesi": len(family_sims),
                        "Profil benzerliği % (V3)": similarity,
                        "TV benzerliği %": tv_similarity,
                        "Olasılık farkı %": 1.0 - similarity,
                        "_market_odds": {
                            label: (
                                (match.get("markets") or {}).get(identity, {}).get("price")
                                if isinstance((match.get("markets") or {}).get(identity), dict)
                                else None
                            )
                            for identity, label in reference_market_columns.items()
                        },
                    })

                comparison_rows.sort(key=lambda r: r["Profil benzerliği % (V3)"], reverse=True)
                st.caption(
                    f"Referans: {selected_fixture.get('home_team')} – {selected_fixture.get('away_team')} · "
                    f"{len(comparison_rows):,} tamamlanmış tarihsel maç (yalnızca açılış profilleri)."
                )

                fa, fb, fc = st.columns(3)
                with fa:
                    league_values = sorted({str(r["Lig"]) for r in comparison_rows if r["Lig"] != "—"}, key=str.casefold)
                    chosen_leagues = st.multiselect("Lig filtresi", league_values, key="market_profile_leagues_v3")
                with fb:
                    home_values = sorted({str(r["Ev sahibi"]) for r in comparison_rows}, key=str.casefold)
                    chosen_home = st.selectbox("Ev sahibi filtresi", ["Tümü"] + home_values, key="market_profile_home_v3")
                with fc:
                    away_values = sorted({str(r["Deplasman"]) for r in comparison_rows}, key=str.casefold)
                    chosen_away = st.selectbox("Deplasman filtresi", ["Tümü"] + away_values, key="market_profile_away_v3")

                if chosen_leagues:
                    comparison_rows = [r for r in comparison_rows if r["Lig"] in chosen_leagues]
                if chosen_home != "Tümü":
                    comparison_rows = [r for r in comparison_rows if r["Ev sahibi"] == chosen_home]
                if chosen_away != "Tümü":
                    comparison_rows = [r for r in comparison_rows if r["Deplasman"] == chosen_away]

                if comparison_rows:
                    st.markdown("##### En yakın geçmiş maçların skor dağılımı (açılış profili)")
                    score_sample_size = st.selectbox(
                        "Skor dağılımı için en yakın maç sayısı",
                        [10, 20, 50, 100],
                        index=1,
                        key="market_profile_score_sample_v3",
                    )
                    nearest_rows = comparison_rows[:score_sample_size]
                    score_counts = _dd(int)
                    for item in nearest_rows:
                        score_counts[item["MS Skoru"]] += 1
                    score_rows = [
                        {
                            "Maç sonu skoru": score,
                            "Adet": count,
                            "Örneklem payı %": count / len(nearest_rows),
                        }
                        for score, count in sorted(score_counts.items(), key=lambda p: (-p[1], p[0]))
                    ]
                    st.dataframe(
                        __import__("pandas").DataFrame(score_rows).style.format({"Örneklem payı %": "{:.1%}"}),
                        use_container_width=True,
                        hide_index=True,
                    )

                display_rows = []
                for rank, row in enumerate(comparison_rows[:500], start=1):
                    display_row = {
                        "Sıra": rank,
                        "Tarih": row["Tarih"],
                        "Lig": row["Lig"],
                        "Ev sahibi": row["Ev sahibi"],
                        "Deplasman": row["Deplasman"],
                        "İY Skoru": row["İY Skoru"],
                        "MS Skoru": row["MS Skoru"],
                        "Ortak market": row["Ortak market"],
                        "Referans market": row["Referans market"],
                        "Market kapsamı %": row["Market kapsamı %"],
                        "Market ailesi": row["Market ailesi"],
                        "Profil benzerliği % (V3)": row["Profil benzerliği % (V3)"],
                        "TV benzerliği %": row["TV benzerliği %"],
                        "Olasılık farkı %": row["Olasılık farkı %"],
                    }
                    display_row.update(row["_market_odds"])
                    display_rows.append(display_row)
                if display_rows:
                    import pandas as pd
                    frame = pd.DataFrame(display_rows)
                    st.dataframe(
                        frame.style.format({
                            "Market kapsamı %": "{:.1%}",
                            "Profil benzerliği % (V3)": "{:.1%}",
                            "TV benzerliği %": "{:.1%}",
                            "Olasılık farkı %": "{:.1%}",
                        }),
                        use_container_width=True,
                        hide_index=True,
                        height=560,
                    )
                else:
                    st.info("Bu filtrelerle yeterli ortak açılış market kapsamına sahip tamamlanmış maç bulunamadı.")
        else:
            st.info("Karşılaştırma için önce yukarıdan bir referans maç seçip oranlarını yükle.")

        st.caption(
            f"Arşiv taraması: {market_stats.get('events_seen', 0):,} maç · "
            f"İndekse alınan: {market_stats.get('indexed', 0):,} maç · "
            f"Toplam açılış/kapanış pazar seçimi: {market_stats.get('market_selections', 0):,}. "
            "Bu bölümde yalnızca açılış oranları ve aynı market yapısı karşılaştırılır."
        )

st.divider()
st.markdown("#### Arşiv yönetimi")
if st.button("ARŞİV İNDEKSİNİ YENİLE"):
    with st.spinner("Arşiv dosyaları yeniden taranıyor..."):
        if hasattr(backend, "clear_archive_caches"):
            backend.clear_archive_caches()
        else:
            backend.historical_index.cache_clear()
        _, stats = backend.historical_index()
    st.success(f"İndeks yenilendi. {stats.get('indexed', 0):,} maç indekslendi.")
with st.expander("Lig adı teşhisi"):
    st.caption("Arşivdeki maçların kaçında lig adı bulunabildiğini ve lig kataloğunun nerede olduğunu gösterir.")
    if st.button("LİG TEŞHİSİNİ ÇALIŞTIR", key="league_diagnostics_run"):
        if hasattr(backend, "league_diagnostics"):
            with st.spinner("Arşiv taranıyor..."):
                st.json(backend.league_diagnostics())
        else:
            _backend_file = Path(getattr(backend, "__file__", "") or "")
            _file_has_new_code = False
            try:
                _file_has_new_code = _backend_file.exists() and "def league_diagnostics" in _backend_file.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass
            st.warning("league_diagnostics fonksiyonu bulunamadı.")
            st.write(f"Uygulamanın kullandığı app.py: `{_backend_file}`")
            if _file_has_new_code:
                st.info("Dosya güncel ama bellekteki eski sürüm kullanılıyor. Sağ alttaki Manage app → Reboot app ile uygulamayı yeniden başlat.")
            else:
                st.error("Bu yoldaki app.py eski sürüm. Güncel app.py dosyasını GitHub'a, streamlit_app.py ile AYNI klasöre ve adı tam olarak 'app.py' olacak şekilde yükle, sonra Reboot app yap.")
st.caption("BSD Analytics · Private archive · Consensus odds")
