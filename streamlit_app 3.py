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

PREDICTION_TOLERANCE = 0.02      # ±0.02 absolute odds difference (exact odds are included)
PREDICTION_MIN_COVERAGE = 0.5    # a candidate must share at least half of the reference markets
PREDICTION_TOLERANCE_MIN_ODDS = 1.10

def _perm_signature(price):
    """Permutation key: whole part stays fixed, the last 3 decimal digits are sorted.

    1.375 -> ("1", "357"); 1.357, 1.537, 1.573, 1.735 and 1.753 give the same key.
    """
    from decimal import Decimal, InvalidOperation

    try:
        number = Decimal(str(price).strip().replace(",", "."))
        if not number.is_finite() or number <= 1:
            return None
        whole, decimals = format(number.quantize(Decimal("0.001")), ".3f").split(".")
        return whole, "".join(sorted(decimals))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _predict_scores(current_markets, exclude_event_id=None):
    """Scan every archived match and return the 2 with the highest match %.

    A market matches when (a) the odds are exactly equal or differ by at most
    PREDICTION_TOLERANCE, OR (b) the permutation rule holds: same whole part and
    the last 3 decimal digits are a permutation of the reference's digits.
    Match % = matching markets / markets present in both matches. Only matches
    with a known full-time score can be candidates.
    """
    from math import ceil

    history, _stats = backend.historical_market_index()
    reference = {}
    for identity, item in (current_markets or {}).items():
        try:
            reference[identity] = float(item["price"])
        except (TypeError, ValueError, KeyError):
            continue
    total = len(reference)
    if not total:
        return []
    reference_signatures = {identity: _perm_signature(price) for identity, price in reference.items()}
    min_common = max(1, ceil(total * PREDICTION_MIN_COVERAGE))
    candidates = []
    for entry in history:
        if exclude_event_id is not None and str(entry.get("event_id")) == str(exclude_event_id):
            continue
        if entry.get("home_score") is None or entry.get("away_score") is None:
            continue
        old = entry["markets"]
        common = exact = within = permuted = matched = 0
        for identity, ref_price in reference.items():
            previous = old.get(identity)
            if previous is None:
                continue
            try:
                price = float(previous["price"])
            except (TypeError, ValueError, KeyError):
                continue
            common += 1
            difference = round(abs(ref_price - price), 3)
            is_exact = difference == 0
            is_within = difference <= PREDICTION_TOLERANCE
            ref_signature = reference_signatures.get(identity)
            is_permuted = ref_signature is not None and ref_signature == _perm_signature(price)
            if is_exact:
                exact += 1
            if is_within:
                within += 1
            if is_permuted and not is_exact:
                permuted += 1
            if is_within or is_permuted:
                matched += 1
        if common < min_common:
            continue
        candidates.append({
            "pct": matched / common * 100.0,
            "matched": matched,
            "exact": exact,
            "within": within,
            "permuted": permuted,
            "common": common,
            "entry": entry,
        })
    candidates.sort(
        key=lambda c: (c["pct"], c["matched"], c["exact"], str(c["entry"].get("date") or "")),
        reverse=True,
    )
    return candidates[:2]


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
        st.metric("Kullanılabilir pazar seçimi", len(current_rows))
        if current_rows:
            st.dataframe(current_rows, use_container_width=True, hide_index=True)
            st.caption("Kaynak: BSD consensus. Her satır bir pazar + seçim + varsa çizgi/periyot kombinasyonudur.")
        else:
            st.warning("Bu maç için arşivde karşılaştırılabilir pazar oranı bulunamadı.")
        st.markdown("##### Tahmin skor")
        if current_markets:
            _predict_key = (str(selected_fixture.get("id")), len(current_markets), "tolerans+permutasyon-v2")
            if st.session_state.get("prediction_cache_key") != _predict_key:
                st.session_state["prediction_cache"] = _predict_scores(
                    current_markets, exclude_event_id=selected_fixture.get("id")
                )
                st.session_state["prediction_cache_key"] = _predict_key
            _top_matches = st.session_state.get("prediction_cache") or []

            def _goal_text(value):
                try:
                    return str(int(float(value)))
                except (TypeError, ValueError):
                    return "?"

            if not _top_matches:
                st.info("Yeterli ortak pazarı olan, skoru bilinen geçmiş maç bulunamadı.")
            else:
                _score_cols = st.columns(len(_top_matches))
                for _idx, (_col, _cand) in enumerate(zip(_score_cols, _top_matches), start=1):
                    _entry = _cand["entry"]
                    _col.metric(
                        f"Tahmin skor {_idx}" + (" (en yüksek %)" if _idx == 1 else ""),
                        f"{_goal_text(_entry.get('home_score'))}–{_goal_text(_entry.get('away_score'))}",
                    )
                st.dataframe(
                    [
                        {
                            "Sıra": _idx,
                            "Tahmin skor": f"{_goal_text(_c['entry'].get('home_score'))}–{_goal_text(_c['entry'].get('away_score'))}",
                            "Eşleşme %": f"{_c['pct']:.1f}%",
                            "Tam oran": _c["exact"],
                            f"±{PREDICTION_TOLERANCE:.2f} içinde": _c["within"],
                            "Permütasyon": _c["permuted"],
                            "Eşleşen pazar": _c["matched"],
                            "Ortak pazar": _c["common"],
                            "Ev sahibi": _c["entry"].get("home_team") or "—",
                            "Deplasman": _c["entry"].get("away_team") or "—",
                            "Tarih": _c["entry"].get("date") or "—",
                            "Lig": _league_label(_c["entry"]) or "—",
                        }
                        for _idx, _c in enumerate(_top_matches, start=1)
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
                st.caption(
                    f"Arşivdeki tüm maçlar, bu maçın {len(current_markets)} pazar oranıyla tam oran ve ±{PREDICTION_TOLERANCE:.2f} toleransla "
                    "ya da permütasyon kuralıyla karşılaştırıldı. Permütasyon: tam kısım aynı kalır, son 3 ondalık rakamın yeri değişir "
                    "(örn. 1.375 ~ 1.357 / 1.537 / 1.573 / 1.735 / 1.753). Bir pazar bu kurallardan en az birine uyarsa eşleşir "
                    "(Eşleşen pazar); \"Permütasyon\" sütunu yalnızca bu kuralla eşleşenleri sayar, birebir aynılar hariç. "
                    "Eşleşme % = eşleşen pazar ÷ iki maçta da bulunan pazar. "
                    "Yalnızca pazarların en az yarısını paylaşan ve skoru bilinen maçlar aday sayılır."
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


with st.container(border=True):
    st.markdown("#### 05 · Tüm pazarlar oran tablosu")
    st.caption("GitHub arşivindeki maçlar ve tüm açılış/kapanış oranları. Referans maç seçildiğinde aynı pazarlar karşılaştırılır; tüm karşılaştırılabilir maçlar eşleşme yüzdesine göre sıralanır.")
    with st.spinner("Arşivdeki tüm pazar oranları tabloya hazırlanıyor..."):
        market_matches, market_stats = backend.historical_market_index()

    if not market_matches:
        st.info("Açılış oranı bulunan geçmiş maç henüz indekslenmemiş.")
    else:
        import hashlib
        import re
        from decimal import Decimal, InvalidOperation

        def _market_column_label(identity, price_row):
            identity_text = str(identity)
            is_closing = identity_text.endswith("::closing")
            base_identity = identity_text[:-len("::closing")] if is_closing else identity_text
            price_type = "closing" if is_closing else "opening"
            label_parts = [
                str(price_row.get("market") or "Pazar"),
                str(price_row.get("period") or "full_time"),
            ]
            if price_row.get("line") is not None:
                label_parts.append(f"Çizgi {price_row['line']}")
            label_parts.append(str(price_row.get("outcome") or "Seçim"))
            label_parts.append("Açılış" if price_type == "opening" else "Kapanış")
            identity_tag = hashlib.sha1(str(base_identity).encode("utf-8")).hexdigest()[:8]
            label_parts.append(f"ID {identity_tag}")
            return " | ".join(label_parts)

        def _digit_signature(value):
            """Whole part must be equal; the three decimals are compared as a multiset (1.374 ~ 1.347, not 3.174)."""
            try:
                number = Decimal(str(value).strip().replace(",", "."))
                if not number.is_finite() or number <= 1:
                    return None
                fixed = number.quantize(Decimal("0.001"))
                whole, decimals = format(fixed, ".3f").split(".")
                return f"{whole}.{''.join(sorted(decimals))}"
            except (InvalidOperation, TypeError, ValueError):
                return None

        def _same_odds(left, right):
            """True when two odds are the same number (3-decimal precision)."""
            try:
                return round(float(left), 3) == round(float(right), 3)
            except (TypeError, ValueError):
                return False

        market_labels = {}
        for match in market_matches:
            for identity, price_row in match.get("markets", {}).items():
                identity = str(identity)
                market_labels[identity] = _market_column_label(identity, price_row)

        reference_identity_prices = {}
        reference_identity_labels = {}
        reference_fixture_id = None
        if current_markets is not None and selected_fixture:
            reference_fixture_id = str(selected_fixture.get("id"))
            archived_reference = next(
                (match for match in market_matches
                 if str(match.get("event_id", "")) == reference_fixture_id),
                None,
            )
            reference_prices = (
                archived_reference.get("markets", {})
                if archived_reference
                else {
                    str(identity): {**item, "price_type": "opening"}
                    for identity, item in current_markets.items()
                }
            )
            for identity, item in reference_prices.items():
                identity = str(identity)
                try:
                    price = float(item["price"])
                except (KeyError, TypeError, ValueError):
                    continue
                reference_identity_prices[identity] = price
                label = market_labels.get(identity) or _market_column_label(identity, item)
                market_labels[identity] = label
                reference_identity_labels[identity] = label

        odds_columns = list(dict.fromkeys(market_labels.values()))
        base_rows = []
        for match in market_matches:
            ht_home = match.get("half_time_home_score")
            ht_away = match.get("half_time_away_score")
            ft_home = match.get("home_score")
            ft_away = match.get("away_score")

            def _result_code(home_goals, away_goals):
                if home_goals is None or away_goals is None:
                    return None
                if home_goals > away_goals:
                    return "1"
                if home_goals < away_goals:
                    return "2"
                return "X"

            ht_score = f"{ht_home}–{ht_away}" if ht_home is not None and ht_away is not None else "—"
            ft_score = f"{ft_home}–{ft_away}" if ft_home is not None and ft_away is not None else "—"
            ht_result = _result_code(ht_home, ht_away)
            ft_result = _result_code(ft_home, ft_away)
            row = {
                "Tarih": match.get("date") or "—",
                "Lig": _league_label(match) or "—",
                "Ev sahibi": match.get("home_team") or "—",
                "Deplasman": match.get("away_team") or "—",
                "İY Skoru": ht_score,
                "MS Skoru": ft_score,
                "HT/FT": f"{ht_result}/{ft_result}" if ht_result and ft_result else "—",
                "_event_id": str(match.get("event_id", "")),
                "_market_prices_by_identity": {},
            }
            for identity, price_row in match.get("markets", {}).items():
                identity = str(identity)
                try:
                    price = float(price_row["price"])
                except (KeyError, TypeError, ValueError):
                    continue
                row[market_labels[identity]] = price
                row["_market_prices_by_identity"][identity] = price
            base_rows.append(row)

        if reference_fixture_id and not any(r.get("_event_id") == reference_fixture_id for r in base_rows):
            reference_row = {
                "Tarih": selected_fixture.get("date") or "—",
                "Lig": _league_label(selected_fixture) or "—",
                "Ev sahibi": selected_fixture.get("home_team") or "—",
                "Deplasman": selected_fixture.get("away_team") or "—",
                "İY Skoru": "—",
                "MS Skoru": "—",
                "HT/FT": "—",
                "_event_id": reference_fixture_id,
                "_market_prices_by_identity": dict(reference_identity_prices),
            }
            for identity, price in reference_identity_prices.items():
                reference_row[reference_identity_labels[identity]] = price
            base_rows.append(reference_row)

        # --- Tarih ve skor filtreleri (yalnızca 05 bölümü) ---
        def _is_reference_row(item):
            return bool(reference_fixture_id and item.get("_event_id") == reference_fixture_id)

        def _score_sort_key(text):
            try:
                home_goals, away_goals = str(text).replace("-", "–").split("–")
                return (int(home_goals), int(away_goals))
            except (TypeError, ValueError):
                return (999, 999)

        def _score_options(column):
            return sorted(
                {item.get(column) for item in base_rows if item.get(column) not in (None, "—")},
                key=_score_sort_key,
            )

        _dated = [
            match_date(item.get("Tarih")) for item in base_rows if not _is_reference_row(item)
        ]
        _dated = [d for d in _dated if d is not None]
        _date_min = min(_dated) if _dated else None
        _date_max = max(_dated) if _dated else None

        _league_names = sorted(
            {str(item.get("Lig")).strip() for item in base_rows if item.get("Lig") not in (None, "—", "")},
            key=str.casefold,
        )
        flt_date, flt_league, flt_ms, flt_ht = st.columns([1.2, 1, 1, 1])
        date_start = date_end = None
        with flt_date:
            if _date_min is not None:
                picked_range = st.date_input(
                    "Maç tarihi aralığı",
                    value=(_date_min, _date_max),
                    key=f"market_table_date_range_{_date_min}_{_date_max}",
                )
                if isinstance(picked_range, (tuple, list)) and len(picked_range) == 2:
                    date_start, date_end = picked_range
                elif isinstance(picked_range, (tuple, list)) and len(picked_range) == 1:
                    date_start = date_end = picked_range[0]
                else:
                    date_start = date_end = picked_range
            else:
                st.caption("Tarih bilgisi olan maç yok.")
        with flt_league:
            league_selected = st.multiselect(
                "Lig (boş = tümü)",
                _league_names,
                key=f"market_table_league_{hash(tuple(_league_names))}",
            )
        with flt_ms:
            ms_selected = st.multiselect(
                "MS skoru (boş = tümü)", _score_options("MS Skoru"), key="market_table_ms_score"
            )
        with flt_ht:
            ht_selected = st.multiselect(
                "İY skoru (boş = tümü)", _score_options("İY Skoru"), key="market_table_ht_score"
            )

        _date_filter_active = (
            date_start is not None and (date_start, date_end) != (_date_min, _date_max)
        )

        def _passes_filters(item):
            if _date_filter_active:
                item_date = match_date(item.get("Tarih"))
                if item_date is None or item_date < date_start or item_date > date_end:
                    return False
            if league_selected and str(item.get("Lig") or "").strip() not in league_selected:
                return False
            if ms_selected and item.get("MS Skoru") not in ms_selected:
                return False
            if ht_selected and item.get("İY Skoru") not in ht_selected:
                return False
            return True

        _rows_before_filters = len(base_rows)
        base_rows = [item for item in base_rows if _is_reference_row(item) or _passes_filters(item)]
        if _date_filter_active or league_selected or ms_selected or ht_selected:
            st.caption(
                f"Tarih/lig/skor filtresi: {len(base_rows):,} / {_rows_before_filters:,} maç kaldı "
                "(referans maç her zaman listede kalır)."
            )

        # --- Çok pazarlı olasılık profili benzerliği ---
        # Market marjını kaldırmak için aynı marketin karşılıklı sonuçları
        # implied probability'ye çevrilir ve toplamı 1 olacak şekilde normalize edilir.
        MARKET_TABLE_MIN_COVERAGE = 0.50

        def _market_profile(markets, selected_price_type="opening"):
            from collections import defaultdict
            import json

            grouped = defaultdict(dict)
            for identity, item in (markets or {}).items():
                identity = str(identity)
                is_closing = identity.endswith("::closing")
                price_type = "closing" if is_closing else "opening"
                if price_type != selected_price_type:
                    continue
                raw_identity = identity[:-len("::closing")] if is_closing else identity
                try:
                    parts = json.loads(raw_identity)
                    if not isinstance(parts, list) or len(parts) != 5:
                        continue
                    market, period, line, outcome, push = parts
                    price = float(item.get("price"))
                    if not (price > 1 and price < float("inf")):
                        continue
                except (ValueError, TypeError, KeyError):
                    continue
                group_key = (str(market), str(period), str(line), str(push))
                grouped[group_key][str(outcome)] = price

            profile = {}
            for group_key, outcomes in grouped.items():
                # İki veya daha fazla sonuç yoksa marjı güvenilir biçimde
                # normalize edemeyiz; bu grubu karşılaştırma dışı bırak.
                if len(outcomes) < 2:
                    continue
                implied = {name: 1.0 / price for name, price in outcomes.items()}
                total = sum(implied.values())
                if total <= 0:
                    continue
                profile[group_key] = {name: value / total for name, value in implied.items()}
            return profile

        reference_price_type = "opening"
        if reference_identity_prices:
            available_types = {
                "closing" if str(identity).endswith("::closing") else "opening"
                for identity in reference_identity_prices
            }
            if len(available_types) > 1:
                reference_price_type = st.selectbox(
                    "Karşılaştırma oranı",
                    ["opening", "closing"],
                    format_func=lambda value: "Açılış oranları" if value == "opening" else "Kapanış oranları",
                    key="market_profile_price_type",
                )
            reference_profile = _market_profile(
                {
                    identity: {"price": price}
                    for identity, price in reference_identity_prices.items()
                },
                reference_price_type,
            )
        else:
            reference_profile = {}

        _min_common_groups = max(1, int(__import__("math").ceil(
            len(reference_profile) * MARKET_TABLE_MIN_COVERAGE
        )))
        comparison_rows = []
        if reference_profile:
            for source_row in base_rows:
                is_reference = bool(
                    reference_fixture_id
                    and source_row.get("_event_id") == reference_fixture_id
                )
                row = {key: value for key, value in source_row.items() if not key.startswith("_")}
                if is_reference:
                    row["Ortak market"] = None
                    row["Karşılaştırılabilir market"] = None
                    row["Market kapsamı %"] = None
                    row["Profil benzerliği %"] = None
                    row["Olasılık farkı %"] = None
                    comparison_rows.append((True, 0, 0, row, {}))
                    continue

                # Yalnızca sonucu arşivlenmiş geçmiş maçlar kıyas havuzuna alınır.
                source_match = next(
                    (match for match in market_matches
                     if str(match.get("event_id", "")) == str(source_row.get("_event_id", ""))),
                    None,
                )
                if not source_match or source_match.get("home_score") is None or source_match.get("away_score") is None:
                    continue

                candidate_profile = _market_profile(source_match.get("markets", {}), reference_price_type)
                common_keys = [
                    key for key, ref_outcomes in reference_profile.items()
                    if key in candidate_profile
                    and set(ref_outcomes) == set(candidate_profile[key])
                ]
                common_count = len(common_keys)
                if common_count < _min_common_groups:
                    continue

                similarities = []
                for key in common_keys:
                    ref_probs = reference_profile[key]
                    cand_probs = candidate_profile[key]
                    # Total variation distance: 0 = identical distribution,
                    # 1 = maximally different. Similarity is its complement.
                    tv_distance = 0.5 * sum(
                        abs(ref_probs[outcome] - cand_probs[outcome])
                        for outcome in ref_probs
                    )
                    similarities.append(max(0.0, 1.0 - tv_distance))

                profile_similarity = sum(similarities) / len(similarities)
                coverage = common_count / len(reference_profile)
                row["Ortak market"] = common_count
                row["Karşılaştırılabilir market"] = len(reference_profile)
                row["Market kapsamı %"] = coverage
                row["Profil benzerliği %"] = profile_similarity
                row["Olasılık farkı %"] = 1.0 - profile_similarity
                comparison_rows.append((
                    False, common_count, len(reference_profile), row, {}
                ))

            comparison_rows.sort(
                key=lambda item: (
                    0 if item[0] else 1,
                    -(item[3].get("Profil benzerliği %") or 0),
                    -item[1],
                    str(item[3].get("Tarih") or ""),
                )
            )
            st.caption(
                f"Referans: {selected_fixture.get('home_team')} – {selected_fixture.get('away_team')} · "
                f"{len(reference_profile):,} karşılaştırılabilir market profili · "
                f"{max(0, len(comparison_rows) - 1):,} tamamlanmış tarihsel maç. "
                "Sıralama market olasılık dağılımlarının benzerliğine göre yapılır."
            )
            st.caption(
                "Yöntem: aynı market/period/çizgi ve aynı sonuç seçenekleri eşleştirilir; "
                "1/oran değerleri market içinde normalize edilerek marj etkisi azaltılır. "
                "Market benzerliği = 1 − toplam değişim uzaklığı. "
                f"Referans marketlerinin en az %{int(MARKET_TABLE_MIN_COVERAGE * 100)}'i ortak olmayan maçlar dışarıda bırakılır. "
                "Açılış ve kapanış profilleri birbirine karıştırılmaz. Bu puan tahmin veya kazanma olasılığı değildir."
            )
            ctl_sort, ctl_home, ctl_away = st.columns(3)
            sort_mode = ctl_sort.selectbox(
                "Sıralama",
                ["Profil benzerliği yüksek → düşük", "Ortak market sayısı yüksek → düşük"],
                key="market_table_sort_mode_v3",
            )
            def _team_names(column, reference_name):
                names = sorted(
                    {str(item.get(column)).strip() for item in base_rows
                     if item.get(column) not in (None, "—", "")},
                    key=str.casefold,
                )
                reference_name = str(reference_name or "").strip()
                if reference_name in names:
                    names.remove(reference_name)
                    names.insert(0, reference_name)
                return names

            _home_names = _team_names("Ev sahibi", selected_fixture.get("home_team"))
            _away_names = _team_names("Deplasman", selected_fixture.get("away_team"))
            home_team_pick = ctl_home.selectbox(
                "Ev sahibi takım (sadece evde oynadığı maçlar)",
                ["Tümü"] + _home_names,
                key="market_table_home_team_v3",
            )
            away_team_pick = ctl_away.selectbox(
                "Deplasman takımı (sadece deplasmanda oynadığı maçlar)",
                ["Tümü"] + _away_names,
                key="market_table_away_team_v3",
            )
            _before_filter = max(0, len(comparison_rows) - 1)
            comparison_rows = [
                item for item in comparison_rows
                if item[0] or (
                    (home_team_pick == "Tümü" or str(item[3].get("Ev sahibi") or "").strip() == home_team_pick)
                    and (away_team_pick == "Tümü" or str(item[3].get("Deplasman") or "").strip() == away_team_pick)
                )
            ]
            _after_filter = max(0, len(comparison_rows) - 1)
            if sort_mode.startswith("Ortak market"):
                comparison_rows.sort(
                    key=lambda item: (0 if item[0] else 1, -item[1],
                                      -(item[3].get("Profil benzerliği %") or 0))
                )
            else:
                comparison_rows.sort(
                    key=lambda item: (0 if item[0] else 1,
                                      -(item[3].get("Profil benzerliği %") or 0),
                                      -item[1])
                )
            comparison_rows = comparison_rows[:501]
            st.caption(
                f"Filtre sonrası: {_after_filter:,} / {_before_filter:,} tarihsel maç · "
                f"tabloda gösterilen: {max(0, len(comparison_rows) - 1):,} maç (+ referans)."
            )
        else:
            comparison_rows = []
            st.info("Seçilen referans için normalize edilebilen en az iki seçenekli market profili bulunamadı.")
        if reference_identity_prices:
                matched = 0
                comparable = 0
                candidate_prices = source_row.get("_market_prices_by_identity", {})
                closeness_scores = []
                for identity, target_signature in reference_signatures.items():
                    if identity not in _usable_reference:
                        continue
                    candidate_price = candidate_prices.get(identity)
                    candidate_signature = _digit_signature(candidate_price)
                    if candidate_signature is None:
                        continue
                    comparable += 1
                    reference_price = reference_identity_prices.get(identity)
                    try:
                        _high = max(float(reference_price), float(candidate_price))
                        closeness_scores.append(
                            max(0.0, 1.0 - abs(float(reference_price) - float(candidate_price)) / _high)
                        )
                    except (TypeError, ValueError, ZeroDivisionError):
                        pass
                    is_match = _new_rule_match(reference_price, candidate_price)
                    if is_match:
                        matched += 1
                        row_match_flags[reference_identity_labels[identity]] = True

                if is_reference:
                    row["Eşleşen pazar"] = None
                    row["Karşılaştırılan pazar"] = None
                    row["Eşleşme %"] = None
                    row["Ort. yakınlık %"] = None
                elif comparable > 0 and comparable >= _min_comparable:
                    row["Eşleşen pazar"] = matched
                    row["Karşılaştırılan pazar"] = comparable
                    row["Eşleşme %"] = matched / comparable
                    row["Ort. yakınlık %"] = (
                        sum(closeness_scores) / len(closeness_scores) if closeness_scores else None
                    )
                else:
                    # Ortak pazar yok ya da referansın pazarlarının yarısından az: karşılaştırma dışı.
                    continue
            comparison_rows.append((is_reference, matched if reference_identity_prices and not is_reference else 0,
                                    comparable if reference_identity_prices and not is_reference else 0,
                                    row, row_match_flags))

        if reference_identity_prices:
            comparison_rows.sort(
                key=lambda item: (
                    0 if item[0] else 1,
                    -(item[1] / item[2]) if item[2] else 0,
                    -(item[3].get("Ort. yakınlık %") or 0),
                    -item[1],
                    str(item[3].get("Tarih") or ""),
                )
            )
            st.caption(
                f"Referans: {selected_fixture.get('home_team')} – {selected_fixture.get('away_team')} · "
                f"{len(reference_profile):,} referans market profili · "
                f"{max(0, len(comparison_rows) - 1):,} karşılaştırılabilir maç. "
                "Sıralama: aşağıdaki \"Sıralama\" seçimine göre (varsayılan: en çok kırmızı, eşitlikte yüksek yüzde). "
                "Profil benzerliği, ortak marketlerin normalize olasılık dağılımlarından hesaplanır. "
                "Tabloda yeterli ortak market kapsamına sahip tamamlanmış geçmiş maçlar listelenir; referans market oranları gösterilir, "
                "yeni kurala uyan oranlar kırmızı işaretlenir."
            )
            st.caption("SARI satır = referans maç. Kırmızı rakam eşleştirmesi kaldırıldı; sıralama market profili benzerliğine dayanır.")
            st.caption(
                "Yeni kural (kırmızı): Normal eşleşmede tam kısım referanstan +1 olmalı ve üç ondalık rakam "
                "hiç değişmeden yalnızca yer değiştirmelidir (1.258 → 2.258, 2.285, 2.825, 2.852, 2.528 veya 2.582). "
                "Özel eşleşmeler: referans 1.xxx ve son iki ondalık hanesi 11 ise adayın son iki hanesi 22/33/44/55/66/77/88/99; "
                "10 ise 10/20/30/40/50/60/70/80/90/00 olmalıdır. Özel eşleşmeler +1/permütasyon şartından bağımsızdır. "
                f"Oranı {min_trivial_odds:.2f}'in altındaki pazarlar sayılmaz; referansın kullanılabilir pazarlarının en az "
                f"%{int(MARKET_TABLE_MIN_COVERAGE * 100)}'ini paylaşmayan maçlar listelenmez. "
                "Ort. yakınlık % eşit yüzdelerde sıralamayı belirler."
            )
            ctl_sort, ctl_home, ctl_away = st.columns(3)
            sort_mode = ctl_sort.selectbox(
                "Sıralama",
                ["En çok kırmızı (eşleşen pazar) → az", "Eşleşme % yüksek → düşük"],
                key="market_table_sort_mode_v2",
            )
            # Takım listeleri arşivdeki TÜM maçlardan (referans maçın takımları dahil) gelir;
            # referans maçın takımı listenin en başında yer alır.
            def _team_names(column, reference_name):
                names = sorted(
                    {str(item.get(column)).strip() for item in base_rows
                     if item.get(column) not in (None, "—", "")},
                    key=str.casefold,
                )
                reference_name = str(reference_name or "").strip()
                if reference_name in names:
                    names.remove(reference_name)
                    names.insert(0, reference_name)
                return names

            _home_names = _team_names("Ev sahibi", selected_fixture.get("home_team"))
            _away_names = _team_names("Deplasman", selected_fixture.get("away_team"))
            home_team_pick = ctl_home.selectbox(
                "Ev sahibi takım (sadece evde oynadığı maçlar)",
                ["Tümü"] + _home_names,
                key="market_table_home_team",
            )
            away_team_pick = ctl_away.selectbox(
                "Deplasman takımı (sadece deplasmanda oynadığı maçlar)",
                ["Tümü"] + _away_names,
                key="market_table_away_team",
            )
            _before_filter = max(0, len(comparison_rows) - 1)
            comparison_rows = [
                item for item in comparison_rows
                if item[0] or (
                    item[1] > 0
                    and (home_team_pick == "Tümü" or str(item[3].get("Ev sahibi") or "").strip() == home_team_pick)
                    and (away_team_pick == "Tümü" or str(item[3].get("Deplasman") or "").strip() == away_team_pick)
                )
            ]
            _after_filter = max(0, len(comparison_rows) - 1)
            if (home_team_pick != "Tümü" or away_team_pick != "Tümü") and _after_filter == 0:
                st.info("Seçtiğin takım için eşleşmesi olan (kırmızı hücreli) maç bulunamadı; yalnızca referans maç gösteriliyor.")
            if sort_mode.startswith("En çok kırmızı"):
                # Önce kırmızı (eşleşen pazar) sayısı, eşitlikte eşleşme yüzdesi.
                comparison_rows.sort(
                    key=lambda item: (
                        0 if item[0] else 1,
                        -item[1],
                        -(item[1] / item[2]) if item[2] else 0,
                        -(item[3].get("Ort. yakınlık %") or 0),
                        str(item[3].get("Tarih") or ""),
                    )
                )
            # Tarayıcıyı/Styler'ı korumak için sabit üst sınır (kutu kaldırıldı).
            comparison_rows = comparison_rows[:501]
            st.caption(
                f"Eşleşmesi olan {_after_filter:,} / {_before_filter:,} karşılaştırılabilir maç · "
                f"tabloda gösterilen: {max(0, len(comparison_rows) - 1):,} maç (+ referans)."
            )
        else:
            comparison_rows.sort(key=lambda item: str(item[3].get("Tarih") or ""))
            st.caption(
                f"{len(comparison_rows):,} maç · {len(odds_columns):,} farklı pazar sütunu. "
                "Karşılaştırma için üst bölümden referans maçı seçip oranlarını getir."
            )

        if reference_identity_prices:
            # Listelenen maçların referans profilindeki oran sütunları gösterilir.
            _reference_labels = set(reference_identity_labels.values())
            shown_odds_columns = [c for c in odds_columns if c in _reference_labels]
        else:
            shown_odds_columns = list(odds_columns)

        # 05 · Tüm pazarlar tablosunda pazar adı ve oran üzerinden görüntü filtresi.
        search_col, odds_col = st.columns([2, 1])
        with search_col:
            market_search = st.text_input(
                "Aranacak pazar",
                placeholder="Örn. Match Winner, Over 2.5, Both Teams To Score",
                key="market_table_market_search",
            ).strip().casefold()
        with odds_col:
            odds_search_raw = st.text_input(
                "Oran",
                placeholder="Örn. 1,85",
                key="market_table_odds_search",
            ).strip()

        if market_search:
            shown_odds_columns = [
                column for column in shown_odds_columns
                if market_search in str(column).casefold()
            ]

        odds_search_value = None
        if odds_search_raw:
            try:
                odds_search_value = float(Decimal(odds_search_raw.replace(",", ".")))
                if not (odds_search_value > 1 and odds_search_value < float("inf")):
                    raise ValueError
            except (InvalidOperation, TypeError, ValueError):
                st.warning("Oran alanına 1'den büyük geçerli bir oran gir. Örnek: 1,85")
                odds_search_value = None

        if market_search or odds_search_value is not None:
            _rows_before_market_search = len(comparison_rows)
            if odds_search_value is not None:
                comparison_rows = [
                    item for item in comparison_rows
                    if item[0] or any(
                        item[3].get(column) is not None
                        and _same_odds(item[3].get(column), odds_search_value)
                        for column in shown_odds_columns
                    )
                ]
            st.caption(
                f"Pazar/oran araması: {len(shown_odds_columns):,} pazar sütunu · "
                f"{len(comparison_rows):,}/{_rows_before_market_search:,} maç"
            )
        if market_search and not shown_odds_columns:
            st.info("Aradığın ifadeyle eşleşen bir pazar sütunu bulunamadı.")

        visible_rows = []
        highlight_flags = []
        for is_reference, matched, comparable, row, row_match_flags in comparison_rows:
            row["Sıra"] = len(visible_rows) + 1
            # Keep the metadata first, then every odds column in archive insertion order.
            ordered = {
                key: row.get(key)
                for key in ["Sıra", "Tarih", "Lig", "Ev sahibi", "Deplasman",
                            "İY Skoru", "MS Skoru", "HT/FT"]
            }
            for column in shown_odds_columns:
                ordered[column] = row.get(column)
            if reference_identity_prices:
                ordered["Ortak market"] = row.get("Ortak market")
                ordered["Karşılaştırılabilir market"] = row.get("Karşılaştırılabilir market")
                ordered["Market kapsamı %"] = row.get("Market kapsamı %")
                ordered["Profil benzerliği %"] = row.get("Profil benzerliği %")
                ordered["Olasılık farkı %"] = row.get("Olasılık farkı %")
            visible_rows.append(ordered)
            highlight_flags.append((is_reference, row_match_flags))

        import pandas as pd
        display_df = pd.DataFrame(visible_rows)
        # Section 05: yellow marks the reference row; similarity is shown numerically.
        # Styler is capped by pandas (styler.render.max_elements), so raise the cap and
        # fall back to the plain table if styling still fails.
        import numpy as np

        def _match_styles(frame):
            grid = np.full(frame.shape, "", dtype=object)
            col_index = {name: i for i, name in enumerate(frame.columns)}
            for pos, (flag_is_reference, flags) in enumerate(highlight_flags):
                if pos >= len(frame):
                    break
                if flag_is_reference:
                    grid[pos, :] = "background-color: #fff2cc; color: #17263b; font-weight: 700"
                    continue
                for column_name in flags:
                    idx = col_index.get(column_name)
                    if idx is not None:
                        grid[pos, idx] = "background-color: #ffc7ce; color: #9c0006; font-weight: 700"
            return pd.DataFrame(grid, index=frame.index, columns=frame.columns)

        try:
            try:
                pd.set_option("styler.render.max_elements", max(262144, int(display_df.size) + 1))
            except Exception:
                pass
            styled_df = display_df.style.apply(_match_styles, axis=None)
            # Tek çağrıda tüm sütunlar: boş değer ("None"/"nan") yerine boşluk, oranlar 3 ondalıkla.
            _cell_formats = {}
            for _col in display_df.columns:
                if _col in ("Market kapsamı %", "Profil benzerliği %", "Olasılık farkı %"):
                    _cell_formats[_col] = "{:.1%}"
                elif _col in ("Sıra", "Ortak market", "Karşılaştırılabilir market"):
                    _cell_formats[_col] = "{:.0f}"
                elif display_df[_col].dtype.kind == "f":
                    _cell_formats[_col] = "{:.3f}"
                else:
                    _cell_formats[_col] = "{}"
            styled_df = styled_df.format(_cell_formats, na_rep="")
            st.dataframe(styled_df, use_container_width=True, hide_index=True, height=560)
        except Exception:
            st.dataframe(display_df, use_container_width=True, hide_index=True, height=560)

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
