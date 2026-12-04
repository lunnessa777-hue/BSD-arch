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

PREDICTION_TOLERANCE = 0.01500        # ±0.015: bu farkın içindeki oranlar "yakın" sayılır
PREDICTION_EXACT_DECIMALS = 3         # tam oran = 3 ondalıklı oran birebir aynı (1.873 = 1.873)
PREDICTION_NEIGHBORS = 120            # model, oran olarak en yakın ~120 maça tam ağırlık verir (uzaktakiler Gauss ile azalır)
PREDICTION_BLEND = 0.3                # 0 = sadece Poisson, 1 = sadece benzer maçların gerçek skor dağılımı
PREDICTION_EXACT_BONUS = 0.0          # tam oran oranı kadar ek ağırlık (0 = kapalı)
PREDICTION_MISSING_PENALTY = 0.05     # iki maçta da olmayan pazar için mesafe cezası (ln-oran farkı² cinsinden)
PREDICTION_MIN_COVERAGE = 0.2         # aday, referans pazarların en az %20'sini paylaşmalı
PREDICTION_MAX_GOALS = 10             # skor tablosu 0..10 gol
PREDICTION_TOP_MATCHES = 10           # tabloda gösterilecek en yakın maç sayısı


def _neighbor_rows(current_markets, exclude_event_id=None):
    """Arşivdeki her skoru bilinen maç için oran mesafesini ve tam oran sayısını hesaplar.

    Mesafe: ortak pazarlarda ln(oran) farklarının karesinin ortalaması (oran ölçeğine duyarlı,
    düşük ve yüksek oranlar adil karşılaştırılır); ortak olmayan pazarlar ceza ile eklenir.
    """
    from math import ceil, log, sqrt

    history, _stats = backend.historical_market_index()
    reference = {}
    for identity, item in (current_markets or {}).items():
        try:
            price = float(item["price"])
        except (TypeError, ValueError, KeyError):
            continue
        if price > 1.0:
            reference[identity] = (round(price, PREDICTION_EXACT_DECIMALS), log(price), price)
    total = len(reference)
    if not total:
        return [], {"scanned": 0, "usable": 0, "total_markets": 0}
    min_common = max(3, ceil(total * PREDICTION_MIN_COVERAGE))
    rows, scanned = [], 0
    for entry in history:
        if exclude_event_id is not None and str(entry.get("event_id")) == str(exclude_event_id):
            continue
        try:
            home = int(float(entry.get("home_score")))
            away = int(float(entry.get("away_score")))
        except (TypeError, ValueError):
            continue
        scanned += 1
        old = entry["markets"]
        common = exact = within = 0
        sq = 0.0
        for identity, (ref_round, ref_log, ref_price) in reference.items():
            previous = old.get(identity)
            if previous is None:
                continue
            try:
                price = float(previous["price"])
            except (TypeError, ValueError, KeyError):
                continue
            if price <= 1.0:
                continue
            common += 1
            diff = log(price) - ref_log
            sq += diff * diff
            if round(price, PREDICTION_EXACT_DECIMALS) == ref_round:
                exact += 1
                within += 1
            elif abs(price - ref_price) <= PREDICTION_TOLERANCE + 1e-9:
                within += 1
        if common < min_common:
            continue
        dist = sqrt((sq + (total - common) * PREDICTION_MISSING_PENALTY) / total)
        rows.append({
            "dist": dist, "exact": exact, "within": within, "common": common,
            "coverage": common / total, "home": min(home, PREDICTION_MAX_GOALS),
            "away": min(away, PREDICTION_MAX_GOALS), "entry": entry,
        })
    rows.sort(key=lambda r: r["dist"])
    return rows, {"scanned": scanned, "usable": len(rows), "total_markets": total}


def _poisson_pmf(lam, size):
    from math import exp, factorial
    lam = max(lam, 0.05)
    return [exp(-lam) * lam ** k / factorial(k) for k in range(size + 1)]


def _scores_from_rows(rows):
    """Yakın maçlardan gol beklentisi + skor olasılıkları (Poisson ile gerçek skor dağılımı karışımı)."""
    from math import exp

    if not rows:
        return None
    k = min(PREDICTION_NEIGHBORS, len(rows))
    bandwidth = max(rows[k - 1]["dist"], 1e-6)
    total = sum_h = sum_a = sum_w2 = 0.0
    empirical = {}
    used = []
    for row in rows:
        z = row["dist"] / bandwidth
        weight = exp(-0.5 * z * z)
        if weight < 1e-4:
            break
        weight *= 1.0 + PREDICTION_EXACT_BONUS * (row["exact"] / row["common"])
        total += weight
        sum_w2 += weight * weight
        sum_h += weight * row["home"]
        sum_a += weight * row["away"]
        key = (row["home"], row["away"])
        empirical[key] = empirical.get(key, 0.0) + weight
        used.append((row, weight))
    if total <= 0:
        return None
    lam_h, lam_a = sum_h / total, sum_a / total
    size = PREDICTION_MAX_GOALS
    pmf_h, pmf_a = _poisson_pmf(lam_h, size), _poisson_pmf(lam_a, size)
    probs = {}
    for h in range(size + 1):
        for a in range(size + 1):
            probs[(h, a)] = (
                PREDICTION_BLEND * empirical.get((h, a), 0.0) / total
                + (1.0 - PREDICTION_BLEND) * pmf_h[h] * pmf_a[a]
            )
    ranked = sorted(probs.items(), key=lambda kv: kv[1], reverse=True)
    return {
        "scores": [{"home": h, "away": a, "prob": p * 100.0} for (h, a), p in ranked[:2]],
        "lam_home": lam_h, "lam_away": lam_a,
        "bandwidth": bandwidth, "neighbors_used": len(used),
        "effective_n": (total * total / sum_w2) if sum_w2 else 0.0,
        "top_matches": [
            dict(row, weight_pct=weight / total * 100.0)
            for row, weight in sorted(used, key=lambda x: x[1], reverse=True)[:PREDICTION_TOP_MATCHES]
        ],
    }


def _predict_scores(current_markets, exclude_event_id=None, diagnostics=None):
    """Hibrit tahmin: ağırlıklı en-yakın-komşu + Poisson. En olası 2 skoru döndürür."""
    rows, stats = _neighbor_rows(current_markets, exclude_event_id)
    result = _scores_from_rows(rows)
    if diagnostics is not None:
        diagnostics.update(stats)
        if result:
            diagnostics.update({k: result[k] for k in ("lam_home", "lam_away", "bandwidth", "neighbors_used", "effective_n")})
    return result


current_markets = st.session_state.get("current_markets")
selected_fixture = st.session_state.get("selected_fixture")
if current_markets is not None and selected_fixture:
    with st.container(border=True):
        st.markdown("#### 03 · Maçın mevcut pazarları")
        st.write(f"**{selected_fixture['home_team']} – {selected_fixture['away_team']}**")
        st.caption(f"{selected_fixture.get('date') or ''} · {_league_label(selected_fixture)} · {'Geçmiş arşiv / açılış oranları' if selected_fixture.get('archive_type') == 'historical' else 'Yaklaşan maç arşivi / güncel oranlar'}")
        current_rows = []
        for item in current_markets.values():
            current_rows.append({
                "Pazar": item["market"],
                "Periyot": item["period"],
                "Çizgi": item.get("line") if item.get("line") is not None else "—",
                "Seçim": item["outcome"],
                "Oran": round(item["price"], 3),
            })
        with st.expander(f"Kullanılabilir pazar seçimi · {len(current_rows)}", expanded=False):
            if current_rows:
                st.dataframe(current_rows, use_container_width=True, hide_index=True)
                st.caption("Kaynak: BSD consensus. Her satır bir pazar + seçim + varsa çizgi/periyot kombinasyonudur.")
            else:
                st.warning("Bu maç için arşivde karşılaştırılabilir pazar oranı bulunamadı.")
        st.markdown("##### Tahmin skor")
        if current_markets:
            _predict_key = (
                str(selected_fixture.get("id")), len(current_markets), "model-v3",
                PREDICTION_NEIGHBORS, PREDICTION_BLEND, PREDICTION_EXACT_BONUS,
                PREDICTION_TOLERANCE, PREDICTION_EXACT_DECIMALS, PREDICTION_MIN_COVERAGE,
            )
            if st.session_state.get("prediction_cache_key") != _predict_key:
                _diag = {}
                st.session_state["prediction_cache"] = _predict_scores(
                    current_markets, exclude_event_id=selected_fixture.get("id"), diagnostics=_diag
                )
                st.session_state["prediction_diag"] = _diag
                st.session_state["prediction_cache_key"] = _predict_key
            _pred = st.session_state.get("prediction_cache")
            _d = st.session_state.get("prediction_diag") or {}

            if not _pred:
                st.info("Yeterli ortak pazarı olan, skoru bilinen geçmiş maç bulunamadı.")
            else:
                _score_cols = st.columns(len(_pred["scores"]) + 1)
                for _idx, (_col, _sc) in enumerate(zip(_score_cols, _pred["scores"]), start=1):
                    _col.metric(
                        f"Tahmin skor {_idx}" + (" (en olası)" if _idx == 1 else ""),
                        f"{_sc['home']}–{_sc['away']}",
                        f"%{_sc['prob']:.1f} olasılık",
                        delta_color="off",
                    )
                _score_cols[-1].metric(
                    "Beklenen gol (ev–dep)", f"{_pred['lam_home']:.2f} – {_pred['lam_away']:.2f}"
                )
                st.markdown("**Modele en çok katkı veren benzer maçlar**")
                st.dataframe(
                    [
                        {
                            "Sıra": _idx,
                            "MS skoru": f"{_m['home']}–{_m['away']}",
                            "Model ağırlığı %": f"{_m['weight_pct']:.1f}%",
                            "Tam oran": _m["exact"] if _m["exact"] else "",
                            f"±{PREDICTION_TOLERANCE:.3f} içinde": _m["within"],
                            "Ortak pazar": _m["common"],
                            "Kapsam": f"{_m['coverage'] * 100:.0f}%",
                            "Ev sahibi": _m["entry"].get("home_team") or "—",
                            "Deplasman": _m["entry"].get("away_team") or "—",
                            "Tarih": _m["entry"].get("date") or "—",
                            "Lig": _league_label(_m["entry"]) or "—",
                        }
                        for _idx, _m in enumerate(_pred["top_matches"], start=1)
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
                st.caption(
                    f"Yöntem: bu maçın {len(current_markets)} pazar oranı, arşivdeki tüm maçlarla ln(oran) farkı üzerinden karşılaştırıldı "
                    "(eksik pazarlara ceza eklenir). En yakın maçlara Gauss ağırlığı verilir; bu ağırlıklardan ev/deplasman gol beklentisi "
                    f"çıkarılır ve Poisson dağılımı ile benzer maçların gerçek skor dağılımı %{(1 - PREDICTION_BLEND) * 100:.0f}/%{PREDICTION_BLEND * 100:.0f} "
                    "karıştırılır. En olası 2 skor gösterilir. Tam oran = 3 ondalıklı oranın birebir aynı olması (yoksa boş)."
                )
                if _d:
                    st.caption(
                        f"Tanı: taranan maç {_d.get('scanned', 0):,} · kullanılabilir {_d.get('usable', 0):,} · "
                        f"modele giren komşu {_d.get('neighbors_used', 0):,} (etkin örnek {_d.get('effective_n', 0):.0f}) · "
                        f"bant genişliği {_d.get('bandwidth', 0):.3f} · pazar sayısı {_d.get('total_markets', 0)}"
                    )
        if st.button("TÜM PAZARLARLA GEÇMİŞ MAÇLARI KARŞILAŞTIR  →", type="primary", use_container_width=True, disabled=not bool(current_markets)):
            with st.spinner("Tüm pazarlar tarihsel açılış oranlarıyla karşılaştırılıyor..."):
                ranked, stats = backend.rank_historical_market_matches(current_markets)
                st.session_state["historical_results"] = ranked
                st.session_state["historical_stats"] = stats
                st.session_state["searched_market_count"] = len(current_markets)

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
