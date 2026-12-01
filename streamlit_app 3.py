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

PREDICTION_TOLERANCE = 0.0070     # 0.70% relative odds difference (two-sided; exact odds included)
PREDICTION_MIN_COVERAGE = 0.5    # a candidate must share at least half of the reference markets
PREDICTION_TOLERANCE_MIN_ODDS = 1.11

def _odds_decimal(price):
    """Parse decimal odds consistently at the archive's 3-decimal precision."""
    from decimal import Decimal, InvalidOperation

    try:
        number = Decimal(str(price).strip().replace(",", "."))
        if not number.is_finite() or number <= 1:
            return None
        return number.quantize(Decimal("0.001"))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _predict_scores(current_markets, exclude_event_id=None):
    """Return all eligible archived matches ranked by odds-market match %.

    A market matches when abs(previous - reference) / reference
    is at most PREDICTION_TOLERANCE.
    Match % = matching markets / markets present in both matches. Only matches
    with a known full-time score can be candidates. The UI uses the top two for
    the headline rows and a configurable nearest-K sample for score frequencies.
    """
    from math import ceil

    history, _stats = backend.historical_market_index()
    from decimal import Decimal

    reference = {}
    for identity, item in (current_markets or {}).items():
        price = _odds_decimal(item.get("price"))
        if price is not None:
            reference[identity] = price
    total = len(reference)
    if not total:
        return []
    min_common = max(1, ceil(total * PREDICTION_MIN_COVERAGE))
    candidates = []
    for entry in history:
        if exclude_event_id is not None and str(entry.get("event_id")) == str(exclude_event_id):
            continue
        if entry.get("home_score") is None or entry.get("away_score") is None:
            continue
        old = entry["markets"]
        common = exact = within = matched = 0
        for identity, ref_price in reference.items():
            previous = old.get(identity)
            if previous is None:
                continue
            price = _odds_decimal(previous.get("price"))
            if price is None:
                continue
            common += 1
            difference = abs(ref_price - price)
            is_exact = difference == Decimal("0.000")
            relative_difference = difference / ref_price
            is_within = relative_difference <= Decimal(str(PREDICTION_TOLERANCE))
            if is_exact:
                exact += 1
            if is_within:
                within += 1
            if is_within:
                matched += 1
        if common < min_common:
            continue
        coverage = common / total * 100.0
        raw_pct = matched / common * 100.0
        # Coverage-adjusted match rate prevents a candidate sharing only a
        # small subset of markets from outranking a broader, equally strong match.
        adjusted_pct = matched / total * 100.0
        candidates.append({
            "pct": raw_pct,
            "coverage": coverage,
            "adjusted_pct": adjusted_pct,
            "matched": matched,
            "exact": exact,
            "within": within,
            "common": common,
            "entry": entry,
        })
    candidates.sort(
        key=lambda c: (
            c["adjusted_pct"], c["pct"], c["exact"], c["common"],
            str(c["entry"].get("date") or "")
        ),
        reverse=True,
    )
    # Keep the full ranked candidate set: the UI shows the top two matches
    # separately and computes score frequencies over a configurable nearest-K sample.
    return candidates


current_markets = st.session_state.get("current_markets")
selected_fixture = st.session_state.get("selected_fixture")

# Match intelligence is shown directly beneath fixture selection, above the odds table.
if selected_fixture:
    st.markdown("##### BSD maç analizi · arşiv")
    _analysis_id = selected_fixture.get("id")
    _analysis_path = backend.DATA_ROOT / "analysis" / "matches" / f"{_analysis_id}.json.gz"
    _analysis_record = backend.read_gzip_json(_analysis_path) if _analysis_path.exists() else None
    if not isinstance(_analysis_record, dict):
        st.info("Bu maç için henüz BSD analiz arşivi yok. GitHub Actions içindeki 'BSD match analysis archive' iş akışı manuel çalıştırıldığında veriler burada görünür.")
    else:
        _sections = _analysis_record.get("sections", {})
        _cols = st.columns(4)
        _cols[0].metric("Veri türü", sum(1 for v in _sections.values() if isinstance(v, dict) and v.get("available")))
        _cols[1].metric("İstatistik", "Var" if _sections.get("stats", {}).get("available") else "Yok")
        _cols[2].metric("Kadro", "Var" if _sections.get("lineups", {}).get("available") else "Yok")
        _cols[3].metric("BSD tahmini", "Var" if _sections.get("prediction", {}).get("available") else "Yok")
        if _sections.get("stats", {}).get("available"):
            _stats_payload = _sections["stats"].get("data") or {}
            _stats_root = _stats_payload.get("stats", _stats_payload) if isinstance(_stats_payload, dict) else {}
            _home_stats = _stats_root.get("home", {}) if isinstance(_stats_root, dict) else {}
            _away_stats = _stats_root.get("away", {}) if isinstance(_stats_root, dict) else {}

            def _stat_detail(_side, _key):
                _value = _side.get(_key) if isinstance(_side, dict) else None
                if isinstance(_value, dict):
                    _actual = _value.get("actual", _value.get("value"))
                    if _actual is not None:
                        return _actual, "Gerçekleşen"
                    _estimated = _value.get("estimated")
                    if _estimated is not None:
                        return _estimated, "Tahmini"
                    return None, "—"
                return _value, "Gerçekleşen" if _value is not None else "—"

            _home_name = selected_fixture.get("home_team", "Ev sahibi")
            _away_name = selected_fixture.get("away_team", "Deplasman")
            _xg_home, _xg_home_source = _stat_detail(_home_stats, "xg")
            _xg_away, _xg_away_source = _stat_detail(_away_stats, "xg")
            _xg_estimated_flag = bool(_stats_payload.get("xg_estimated")) if isinstance(_stats_payload, dict) else False

            with st.expander("Maç istatistikleri ve xG karşılaştırması", expanded=True):
                if _xg_home is not None or _xg_away is not None:
                    _xg_cols = st.columns(2)
                    _xg_cols[0].metric(f"{_home_name} · xG", str(_xg_home if _xg_home is not None else "—"))
                    _xg_cols[1].metric(f"{_away_name} · xG", str(_xg_away if _xg_away is not None else "—"))
                    _xg_sources = sorted({_xg_home_source, _xg_away_source} - {"—"})
                    if _xg_estimated_flag or "Tahmini" in _xg_sources:
                        st.caption("xG değerlerinden en az biri tahminidir; kaynak bunu gerçekleşen xG olarak işaretlemiyor.")
                    else:
                        st.caption("xG, arşiv kaynağındaki gerçekleşen değer alanından alındı.")
                else:
                    st.info("Bu maç için xG değeri arşivlenmemiş.")

                _count_rows = []
                for _label, _key in (
                    ("Toplam şut", "total_shots"),
                    ("İsabetli şut", "shots_on_target"),
                    ("Korner", "corner_kicks"),
                    ("Faul", "fouls"),
                    ("Ofsayt", "offsides"),
                ):
                    _hv, _ = _stat_detail(_home_stats, _key)
                    _av, _ = _stat_detail(_away_stats, _key)
                    if _hv is not None or _av is not None:
                        _count_rows.append({
                            "İstatistik": _label,
                            _home_name: _hv if isinstance(_hv, (int, float)) else None,
                            _away_name: _av if isinstance(_av, (int, float)) else None,
                        })
                if _count_rows:
                    st.markdown("**Şut ve maç içi aksiyonlar**")
                    st.bar_chart(
                        __import__("pandas").DataFrame(_count_rows).set_index("İstatistik"),
                        use_container_width=True,
                    )

                _pos_home, _ = _stat_detail(_home_stats, "ball_possession")
                _pos_away, _ = _stat_detail(_away_stats, "ball_possession")
                if _pos_home is not None or _pos_away is not None:
                    _pos_cols = st.columns(2)
                    _pos_cols[0].metric(f"{_home_name} · topa sahip olma", f"{_pos_home}%")
                    _pos_cols[1].metric(f"{_away_name} · topa sahip olma", f"{_pos_away}%")
                if not _count_rows and _xg_home is None and _xg_away is None:
                    st.info("Karşılaştırılabilir istatistik alanı bulunmuyor.")
                with st.expander("Ham istatistik verisini görüntüle"):
                    st.json(_stats_payload)
        if _sections.get("lineups", {}).get("available"):
            with st.expander("Ham kadro verisi · ilk 11 ve yedekler"):
                st.json(_sections["lineups"].get("data"))
            _lineup_data = _sections["lineups"].get("data") or {}
            _unavailable = _lineup_data.get("unavailable_players", {}) if isinstance(_lineup_data, dict) else {}
            _unavailable_rows = []
            if isinstance(_unavailable, dict):
                for _side, _side_label in (("home", selected_fixture.get("home_team", "Ev sahibi")), ("away", selected_fixture.get("away_team", "Deplasman"))):
                    _side_unavailable = _unavailable.get(_side, [])
                    if isinstance(_side_unavailable, list):
                        for _player in _side_unavailable:
                            if isinstance(_player, dict):
                                _unavailable_rows.append({
                                    "Takım": _side_label,
                                    "Oyuncu": _player.get("name") or _player.get("short_name") or "—",
                                    "Durum": _player.get("status") or "—",
                                    "Neden": _player.get("reason") or "—",
                                })
            if _unavailable_rows:
                with st.expander("Maç kadrosunda bildirilen eksikler", expanded=True):
                    st.dataframe(_unavailable_rows, use_container_width=True, hide_index=True)
        if _sections.get("prediction", {}).get("available"):
            with st.expander("Ham BSD tahmin verisi"):
                st.json(_sections["prediction"].get("data"))
                st.caption("Bağımsız karşılaştırma kaynağıdır; bizim modellerimizin yerine geçmez.")
        if _sections.get("details", {}).get("available"):
            _details = _sections["details"].get("data") or {}
            if isinstance(_details, dict) and isinstance(_details.get("event"), dict):
                _details = _details["event"]
            _referee = _details.get("referee") or _details.get("referee_name") or "—"
            _venue = _details.get("venue") or _details.get("venue_name") or "—"
            _home_coach = _details.get("home_coach") or _details.get("home_manager") or "—"
            _away_coach = _details.get("away_coach") or _details.get("away_manager") or "—"
            with st.expander("Maç detayları · hakem, teknik direktör ve stat"):
                st.write({"Hakem": _referee, "Stat": _venue, "Ev sahibi teknik direktör": _home_coach, "Deplasman teknik direktör": _away_coach})
                st.json(_details)
        if _sections.get("incidents", {}).get("available"):
            _incident_payload = _sections["incidents"].get("data") or {}
            _incident_rows = _incident_payload.get("incidents", []) if isinstance(_incident_payload, dict) else []
            if isinstance(_incident_rows, list) and _incident_rows:
                _incident_labels = {
                    "goal": "Gol", "penalty": "Penaltı", "own_goal": "Kendi kalesine gol",
                    "yellow_card": "Sarı kart", "red_card": "Kırmızı kart",
                    "yellow_red_card": "İkinci sarı / kırmızı kart",
                    "substitution": "Oyuncu değişikliği", "var": "VAR",
                    "injury": "Sakatlık", "period": "Devre / maç durumu",
                }
                def _incident_minute(item):
                    value = item.get("minute")
                    try:
                        import re as _re
                        found = _re.search(r"\d+", str(value))
                        return int(found.group()) if found else 999
                    except Exception:
                        return 999
                _incident_rows = sorted(
                    [item for item in _incident_rows if isinstance(item, dict)],
                    key=_incident_minute,
                )
                _timeline = []
                for _incident in _incident_rows:
                    _raw_type = str(_incident.get("type") or "event").strip().lower()
                    _kind = _incident_labels.get(_raw_type, _raw_type.replace("_", " ").capitalize())
                    _minute = _incident.get("minute")
                    _home_after = _incident.get("home_score")
                    _away_after = _incident.get("away_score")
                    _score_after = (
                        f"{_home_after}–{_away_after}"
                        if _home_after is not None and _away_after is not None else "—"
                    )
                    _timeline.append({
                        "Dakika": f"{_minute}'" if _minute not in (None, "") else "—",
                        "Olay": _kind,
                        "Açıklama": _incident.get("text") or "—",
                        "Skor": _score_after,
                    })
                with st.expander("Maç akışı · kronolojik olaylar", expanded=True):
                    st.dataframe(
                        _timeline,
                        use_container_width=True,
                        hide_index=True,
                        height=min(420, 38 + 35 * len(_timeline)),
                    )
                    st.caption(f"Arşivde bulunan {len(_timeline)} olay, dakika sırasına göre listelendi.")
                    with st.expander("Ham olay verisini görüntüle"):
                        st.json(_incident_payload)
            else:
                st.caption("Bu maç için arşivde görüntülenebilir olay kaydı bulunmuyor.")
        # Current team form/squad is only valid for a future fixture. Showing
        # today's squad on an old match would leak information from after kickoff.
        if selected_fixture.get("archive_type") != "historical":
            _analysis_event = _analysis_record.get("event", {}) or {}
            for _side, _side_label in (("home", "Ev sahibi"), ("away", "Deplasman")):
                _team_id = _analysis_event.get(f"{_side}_team_id")
                _team_obj = _analysis_event.get(f"{_side}_team") or _analysis_event.get(_side)
                if not _team_id and isinstance(_team_obj, dict):
                    _team_id = _team_obj.get("id") or _team_obj.get("team_id")
                if not _team_id:
                    continue
                _team_file = backend.DATA_ROOT / "analysis" / "teams" / f"{_team_id}.json.gz"
                _team_record = backend.read_gzip_json(_team_file) if _team_file.exists() else None
                if not isinstance(_team_record, dict):
                    continue
                with st.expander(f"{_side_label} · son form ve kadro durumu", expanded=True):
                    _team_sections = _team_record.get("sections", {})
                    _form_section = _team_sections.get("form") or {}
                    _form = _form_section.get("data") if isinstance(_form_section, dict) else None
                    if isinstance(_form, dict):
                        _overall = _form.get("overall", {}) if isinstance(_form.get("overall"), dict) else {}
                        _home_form = _form.get("home", {}) if isinstance(_form.get("home"), dict) else {}
                        _away_form = _form.get("away", {}) if isinstance(_form.get("away"), dict) else {}
                        st.caption(
                            f"Form dönemi: {_form.get('from_date', '—')} – {_form.get('to_date', '—')} "
                            f"· {_overall.get('matches', 0)} maçlık genel örneklem"
                        )
                        _form_cols = st.columns(4)
                        _form_cols[0].metric("Form dizisi", str(_overall.get("form") or "—"))
                        _form_cols[1].metric("Galibiyet", str(_overall.get("won", "—")))
                        _form_cols[2].metric("Beraberlik", str(_overall.get("drawn", "—")))
                        _form_cols[3].metric("Mağlubiyet", str(_overall.get("lost", "—")))
                        _overall_cols = st.columns(4)
                        _overall_cols[0].metric("Attığı gol", str(_overall.get("goals_for", "—")))
                        _overall_cols[1].metric("Yediği gol", str(_overall.get("goals_against", "—")))
                        _overall_cols[2].metric("Maç başı puan", str(_overall.get("points_per_match", "—")))
                        _overall_cols[3].metric("Örneklem", str(_overall.get("matches", "—")))
                        _split_rows = []
                        for _split_label, _split in (("Genel", _overall), ("İç saha", _home_form), ("Deplasman", _away_form)):
                            if _split:
                                _split_rows.append({
                                    "Bölüm": _split_label, "Maç": _split.get("matches", "—"),
                                    "G": _split.get("won", "—"), "B": _split.get("drawn", "—"),
                                    "M": _split.get("lost", "—"), "Attığı": _split.get("goals_for", "—"),
                                    "Yediği": _split.get("goals_against", "—"),
                                    "Puan/maç": _split.get("points_per_match", "—"),
                                    "Form": _split.get("form", "—"),
                                })
                        if _split_rows:
                            st.dataframe(_split_rows, use_container_width=True, hide_index=True)
                    elif _form_section.get("available") is False:
                        st.caption("Takım formu uç noktası bu kayıt için veri döndürmedi.")
                    _squad_section = _team_sections.get("squad") or {}
                    _squad = _squad_section.get("data") if isinstance(_squad_section, dict) else None
                    if isinstance(_squad, dict):
                        _players = _squad.get("players", [])
                        st.caption(f"Kadro kaydı: {_squad.get('count', len(_players))} oyuncu")
                    elif isinstance(_squad, list):
                        _players = _squad
                    else:
                        _players = []
                    _status_map = {
                        "injured": "Sakat", "injury": "Sakat", "doubtful": "Şüpheli",
                        "suspended": "Cezalı", "unavailable": "Oynayamaz",
                        "available": "Uygun", "fit": "Hazır",
                    }
                    _missing = [
                        p for p in _players if isinstance(p, dict)
                        and str(p.get("availability") or "").strip().lower() in _status_map
                        and _status_map[str(p.get("availability") or "").strip().lower()] not in ("Uygun", "Hazır")
                    ]
                    if _missing:
                        st.markdown("**Eksik / durumu belirsiz oyuncular**")
                        st.dataframe([{
                            "Oyuncu": p.get("name") or p.get("short_name") or "—",
                            "Pozisyon": p.get("position") or "—",
                            "Durum": _status_map.get(str(p.get("availability") or "").strip().lower(), p.get("availability")),
                            "Neden": p.get("injury_type") or "—",
                            "Tahmini dönüş": p.get("injury_expected_return") or "—",
                            "Son oynadığı": p.get("last_played_at") or "—",
                        } for p in _missing], use_container_width=True, hide_index=True)
                    elif _squad is not None:
                        st.caption("Kadro arşivinde sakat, cezalı veya şüpheli olarak işaretlenmiş oyuncu bulunmuyor.")
                    else:
                        st.caption("Kadro verisi bu takım için arşivlenmemiş.")
        else:
            st.caption("Geçmiş maçta güncel form ve kadro verisi gösterilmez; maç sonrasındaki bilgiler geçmiş analize sızdırılmaz.")
        _history_dir = backend.DATA_ROOT / "analysis" / "odds_history" / str(_analysis_id)
        _history_files = sorted(_history_dir.glob("*.json.gz")) if _history_dir.exists() else []
        st.caption(f"Oran hareket arşivi: {len(_history_files)} zaman damgalı consensus kaydı · Son güncelleme: {_analysis_record.get('updated_at_utc', 'bilinmiyor')}")
        if len(_history_files) >= 2:
            _movement = {}
            for _snapshot_file in _history_files:
                _snapshot = backend.read_gzip_json(_snapshot_file) or {}
                _snapshot_rows = _snapshot.get("data", []) if isinstance(_snapshot, dict) else []
                for _row in _snapshot_rows:
                    if not isinstance(_row, dict):
                        continue
                    _market_key = (
                        _row.get("market"), _row.get("period"), _row.get("line"), _row.get("outcome")
                    )
                    _price = _row.get("decimal_odds") or _row.get("current_decimal_odds") or _row.get("price")
                    try:
                        _price = float(_price)
                    except (TypeError, ValueError):
                        continue
                    if _price <= 1:
                        continue
                    if _market_key not in _movement:
                        _movement[_market_key] = {"first": _price, "last": _price, "observations": 0}
                    _movement[_market_key]["last"] = _price
                    _movement[_market_key]["observations"] += 1
            _movement_rows = []
            for _key, _value in _movement.items():
                if _value["observations"] < 2:
                    continue
                _change = (_value["last"] / _value["first"] - 1) * 100
                _movement_rows.append({
                    "Pazar": _key[0] or "—", "Periyot": _key[1] or "—",
                    "Çizgi": _key[2] if _key[2] is not None else "—",
                    "Seçim": _key[3] or "—", "İlk oran": round(_value["first"], 3),
                    "Son oran": round(_value["last"], 3), "Değişim %": round(_change, 2),
                    "Gözlem": _value["observations"],
                })
            if _movement_rows:
                with st.expander("Consensus oran hareketleri"):
                    st.dataframe(
                        sorted(_movement_rows, key=lambda row: abs(row["Değişim %"]), reverse=True),
                        use_container_width=True, hide_index=True,
                    )
            else:
                st.caption("Henüz aynı pazar/seçim için iki farklı zamanlı oran gözlemi yok.")

    # Compact, schema-verified match intelligence summary.
    if isinstance(_analysis_record, dict):
        _verified_sections = _analysis_record.get("sections", {})
        _verified_stats = (_verified_sections.get("stats") or {}).get("data") or {}
        _verified_stats_root = _verified_stats.get("stats", _verified_stats) if isinstance(_verified_stats, dict) else {}
        _verified_home = _verified_stats_root.get("home", {}) if isinstance(_verified_stats_root, dict) else {}
        _verified_away = _verified_stats_root.get("away", {}) if isinstance(_verified_stats_root, dict) else {}
        _verified_prediction = (_verified_sections.get("prediction") or {}).get("data") or {}
        _verified_markets = _verified_prediction.get("markets", {}) if isinstance(_verified_prediction, dict) else {}
        _verified_result = _verified_markets.get("match_result", {}) if isinstance(_verified_markets, dict) else {}
        _verified_xg = _verified_markets.get("expected_goals", {}) if isinstance(_verified_markets, dict) else {}
        _verified_model = _verified_prediction.get("model", {}) if isinstance(_verified_prediction, dict) else {}
        _verified_lineups = (_verified_sections.get("lineups") or {}).get("data") or {}
        _verified_lineup_root = _verified_lineups.get("lineups", {}) if isinstance(_verified_lineups, dict) else {}
        _verified_has_summary = bool(_verified_stats or _verified_markets or _verified_lineup_root)
        if _verified_has_summary:
            with st.expander("Maç istihbaratı · doğrulanmış alanlardan özet", expanded=True):
                _summary_cols = st.columns(4)
                _summary_cols[0].metric("BSD ev sahibi olasılığı", f"{float(_verified_result['prob_home']):.1f}%" if isinstance(_verified_result, dict) and isinstance(_verified_result.get("prob_home"), (int, float)) else "—")
                _summary_cols[1].metric("BSD beraberlik olasılığı", f"{float(_verified_result['prob_draw']):.1f}%" if isinstance(_verified_result, dict) and isinstance(_verified_result.get("prob_draw"), (int, float)) else "—")
                _summary_cols[2].metric("BSD deplasman olasılığı", f"{float(_verified_result['prob_away']):.1f}%" if isinstance(_verified_result, dict) and isinstance(_verified_result.get("prob_away"), (int, float)) else "—")
                _summary_cols[3].metric("Model güveni", str(_verified_model.get("confidence", "—")) if isinstance(_verified_model, dict) else "—")
                if isinstance(_verified_lineup_root, dict):
                    _formations = []
                    for _side, _side_label in (("home", selected_fixture.get("home_team", "Ev sahibi")), ("away", selected_fixture.get("away_team", "Deplasman"))):
                        _side_lineup = _verified_lineup_root.get(_side, {})
                        if isinstance(_side_lineup, dict):
                            _formations.append({"Takım": _side_label, "Diziliş": _side_lineup.get("formation", "—"), "Oyuncu": len(_side_lineup.get("players", [])) if isinstance(_side_lineup.get("players"), list) else 0, "Yedek": len(_side_lineup.get("substitutes", [])) if isinstance(_side_lineup.get("substitutes"), list) else 0})
                    if _formations:
                        st.dataframe(_formations, use_container_width=True, hide_index=True)
                st.caption("Olasılıklar BSD tahmin kaynağına aittir; garanti veya bağımsız model çıktısı değildir.")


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
            # Cache key must include actual odds and market identities, not only
            # fixture ID/count; odds can refresh while the number of markets stays fixed.
            _market_fingerprint = tuple(sorted(
                (str(identity), str(_odds_decimal(item.get("price"))))
                for identity, item in current_markets.items()
            ))
            _predict_key = (
                str(selected_fixture.get("id")),
                _market_fingerprint,
                PREDICTION_TOLERANCE,
                PREDICTION_MIN_COVERAGE,
                "relative-tolerans-0070+coverage-rank-v8-no-permutation",
            )
            if st.session_state.get("prediction_cache_key") != _predict_key:
                st.session_state["prediction_cache"] = _predict_scores(
                    current_markets, exclude_event_id=selected_fixture.get("id")
                )
                st.session_state["prediction_cache_key"] = _predict_key
            _all_matches = st.session_state.get("prediction_cache") or []
            _top_matches = _all_matches[:2]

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
                            "Pazar kapsama %": f"{_c['coverage']:.1f}%",
                            "Düzeltilmiş eşleşme %": f"{_c['adjusted_pct']:.1f}%",
                            "Tam oran": _c["exact"],
                            f"%{PREDICTION_TOLERANCE * 100:.2f} oransal tolerans içinde": _c["within"],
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
                st.markdown("##### Maçtan önceki günlerdeki benzer maçların skor dağılımı")
                from datetime import date as _date_type, datetime as _datetime_type, timedelta as _timedelta

                def _calendar_date(value):
                    if value in (None, ""):
                        return None
                    if isinstance(value, _datetime_type):
                        return value.date()
                    if isinstance(value, _date_type):
                        return value
                    _date_text = str(value).strip()
                    try:
                        return _datetime_type.fromisoformat(_date_text.replace("Z", "+00:00")).date()
                    except (TypeError, ValueError):
                        try:
                            return _date_type.fromisoformat(_date_text[:10])
                        except (TypeError, ValueError):
                            return None

                _target_date = _calendar_date(selected_fixture.get("date"))
                _lookback_days = st.selectbox(
                    "Maçtan önceki kaç gün incelensin?",
                    [1, 2, 3],
                    index=1,
                    format_func=lambda days: f"Son {days} gün",
                    key="prediction_score_lookback_days",
                )
                _sample_options = [10, 20, 50, 100, 200]
                _sample_k = st.selectbox(
                    "Bu dönem içindeki en yakın maç sayısı",
                    _sample_options,
                    index=1,
                    key="prediction_score_nearest_k",
                )
                if _target_date is not None:
                    _window_start = _target_date - _timedelta(days=_lookback_days)
                    _window_matches = [
                        candidate for candidate in _all_matches
                        if (_candidate_date := _calendar_date(candidate["entry"].get("date"))) is not None
                        and _window_start <= _candidate_date < _target_date
                    ]
                    _nearest_sample = _window_matches[:_sample_k]
                else:
                    _window_start = None
                    _window_matches = []
                    _nearest_sample = []

                if _nearest_sample:
                    from collections import defaultdict

                    _score_groups = defaultdict(list)
                    for _candidate in _nearest_sample:
                        _historical_entry = _candidate["entry"]
                        _score_key = (
                            _goal_text(_historical_entry.get("home_score")),
                            _goal_text(_historical_entry.get("away_score")),
                        )
                        _score_groups[_score_key].append(_candidate)

                    _score_distribution = []
                    for (_home_goals, _away_goals), _group in _score_groups.items():
                        _count = len(_group)
                        _score_distribution.append({
                            "Skor": f"{_home_goals}–{_away_goals}",
                            "Tekrar": _count,
                            "Örneklem payı %": _count / len(_nearest_sample) * 100.0,
                            "Ortalama eşleşme %": sum(x["pct"] for x in _group) / _count,
                            "Ortalama kapsama %": sum(x["coverage"] for x in _group) / _count,
                            "Ortalama düzeltilmiş %": sum(x["adjusted_pct"] for x in _group) / _count,
                            "En yüksek eşleşme %": max(x["pct"] for x in _group),
                        })
                    _score_distribution.sort(
                        key=lambda row: (row["Tekrar"], row["Ortalama eşleşme %"]),
                        reverse=True,
                    )
                    st.caption(
                        f"{_window_start.isoformat()} – {(_target_date - _timedelta(days=1)).isoformat()} tarihleri arasında "
                        f"oynanan {len(_window_matches)} benzer maç bulundu; benzerlik sırasındaki ilk "
                        f"{len(_nearest_sample)} sonuçlanmış maç incelendi. "
                        "Örneklem payı yalnızca seçilen geçmiş dönem içindeki tekrar oranıdır; gelecek maç için kalibre edilmiş olasılık değildir."
                    )
                    st.dataframe(
                        [
                            {
                                **row,
                                "Örneklem payı %": f"{row['Örneklem payı %']:.1f}%",
                                "Ortalama eşleşme %": f"{row['Ortalama eşleşme %']:.1f}%",
                                "Ortalama kapsama %": f"{row['Ortalama kapsama %']:.1f}%",
                                "Ortalama düzeltilmiş %": f"{row['Ortalama düzeltilmiş %']:.1f}%",
                                "En yüksek eşleşme %": f"{row['En yüksek eşleşme %']:.1f}%",
                            }
                            for row in _score_distribution
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                else:
                    if _target_date is None:
                        st.warning("Seçilen maçın tarihi okunamadığı için maç öncesi dönem hesaplanamadı.")
                    else:
                        st.info(
                            f"{_window_start.isoformat()} – {(_target_date - _timedelta(days=1)).isoformat()} "
                            "aralığında ortak pazar ve skor koşullarını sağlayan geçmiş maç bulunamadı."
                        )

                st.caption(
                    "Sıralama, ortak pazarlardaki eşleşme oranını pazar kapsama oranıyla düzelterek yapılır. "
                    f"Arşivdeki tüm maçlar, bu maçın {len(current_markets)} pazar oranıyla tam eşleşme veya %{PREDICTION_TOLERANCE * 100:.2f} oransal toleransla karşılaştırıldı. "
                    "Bir pazar, mutlak oran farkının analiz oranına bölünmesiyle bulunan değer toleransın içindeyse eşleşir (Eşleşen pazar). "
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
    st.caption(
        "Seçilen maçın market olasılık profili, arşivdeki tamamlanmış maçların profilleriyle karşılaştırılır. "
        "Eski rakam-permütasyon ve son-hane kuralları bu bölümden kaldırılmıştır."
    )
    with st.spinner("Arşivdeki market profilleri hazırlanıyor..."):
        market_matches, market_stats = backend.historical_market_index()

    if not market_matches:
        st.info("Açılış oranı bulunan geçmiş maç henüz indekslenmemiş.")
    else:
        import json
        import math
        from collections import defaultdict
        from decimal import Decimal, InvalidOperation

        def _market_column_label(identity, item):
            raw = str(identity)
            closing = raw.endswith("::closing")
            if closing:
                raw = raw[:-len("::closing")]
            try:
                market, period, line, outcome, push = json.loads(raw)
            except (ValueError, TypeError):
                market, period, line, outcome, push = "Pazar", "", "", raw, ""
            parts = [str(market), str(period)]
            if line not in (None, ""):
                parts.append(f"Çizgi {line}")
            parts.extend([str(outcome), "Kapanış" if closing else "Açılış"])
            return " | ".join(parts)

        reference_fixture_id = None
        reference_prices = {}
        reference_match = None
        if current_markets is not None and selected_fixture:
            reference_fixture_id = str(selected_fixture.get("id"))
            reference_match = next(
                (m for m in market_matches
                 if str(m.get("event_id", "")) == reference_fixture_id),
                None,
            )
            if reference_match:
                reference_prices = reference_match.get("markets", {})
            else:
                reference_prices = {
                    str(identity): {**item, "price_type": "opening"}
                    for identity, item in current_markets.items()
                }

        def _js_similarity(prob_a, prob_b):
            """Return 1 - sqrt(Jensen-Shannon divergence), bounded to [0, 1]."""
            outcomes = set(prob_a) | set(prob_b)
            midpoint = {
                outcome: (prob_a.get(outcome, 0.0) + prob_b.get(outcome, 0.0)) / 2.0
                for outcome in outcomes
            }
            divergence = 0.0
            for outcome in outcomes:
                pa = prob_a.get(outcome, 0.0)
                pb = prob_b.get(outcome, 0.0)
                pm = midpoint[outcome]
                if pa > 0:
                    divergence += 0.5 * pa * math.log2(pa / pm)
                if pb > 0:
                    divergence += 0.5 * pb * math.log2(pb / pm)
            return 1.0 - math.sqrt(max(0.0, min(1.0, divergence)))

        def _build_profile(markets, price_type):
            grouped = defaultdict(dict)
            for identity, item in (markets or {}).items():
                identity = str(identity)
                is_closing = identity.endswith("::closing")
                if ("closing" if is_closing else "opening") != price_type:
                    continue
                raw_identity = identity[:-len("::closing")] if is_closing else identity
                try:
                    parts = json.loads(raw_identity)
                    if not isinstance(parts, list) or len(parts) != 5:
                        continue
                    market, period, line, outcome, push = parts
                    price = float(item.get("price"))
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
                implied = {outcome: 1.0 / price for outcome, price in prices.items()}
                total = sum(implied.values())
                if total > 0:
                    profile[key] = {outcome: probability / total
                                    for outcome, probability in implied.items()}
            return profile

        comparison_rows = []
        if reference_prices:
            available_types = {
                "closing" if str(identity).endswith("::closing") else "opening"
                for identity in reference_prices
            }
            if len(available_types) > 1:
                selected_price_type = st.selectbox(
                    "Karşılaştırma oranı",
                    ["opening", "closing"],
                    format_func=lambda value: "Açılış oranları" if value == "opening" else "Kapanış oranları",
                    key="market_profile_price_type_v2",
                )
            else:
                selected_price_type = next(iter(available_types))
            reference_profile = _build_profile(reference_prices, selected_price_type)
            reference_market_columns = {}
            for identity, item in reference_prices.items():
                identity = str(identity)
                is_closing = identity.endswith("::closing")
                if ("closing" if is_closing else "opening") == selected_price_type:
                    reference_market_columns[identity] = _market_column_label(identity, item)
            if not reference_profile:
                st.warning("Referans maçta normalize edilebilecek en az iki sonuçlu market bulunamadı.")
            else:
                min_coverage = st.slider(
                    "Asgari ortak market kapsamı",
                    min_value=0.25, max_value=1.0, value=0.50, step=0.05,
                    format="%.0f%%",
                    key="market_profile_min_coverage",
                )
                min_common = max(1, int(__import__("math").ceil(len(reference_profile) * min_coverage)))

                for match in market_matches:
                    if str(match.get("event_id", "")) == reference_fixture_id:
                        continue
                    # Yalnızca skoru bilinen, tamamlanmış maçları tarihsel örnek kabul et.
                    if match.get("home_score") is None or match.get("away_score") is None:
                        continue
                    candidate_profile = _build_profile(match.get("markets", {}), selected_price_type)
                    common = [
                        key for key, ref in reference_profile.items()
                        if key in candidate_profile
                        and set(ref) == set(candidate_profile[key])
                    ]
                    if len(common) < min_common:
                        continue

                    # Eski ölçüyü karşılaştırma amacıyla koru.
                    tv_similarities = []
                    # V2: Jensen-Shannon benzerliği; aynı market ailesindeki
                    # farklı çizgiler önce kendi içinde ortalanır, sonra her
                    # market ailesi eşit ağırlık alır.
                    family_similarities = defaultdict(list)
                    for key in common:
                        ref = reference_profile[key]
                        candidate = candidate_profile[key]
                        tv_distance = 0.5 * sum(abs(ref[o] - candidate[o]) for o in ref)
                        tv_similarities.append(1.0 - tv_distance)
                        family_key = (key[0], key[1])  # market + period
                        family_similarities[family_key].append(
                            _js_similarity(ref, candidate)
                        )

                    family_scores = [
                        sum(values) / len(values)
                        for values in family_similarities.values()
                    ]
                    similarity = sum(family_scores) / len(family_scores)
                    tv_similarity = sum(tv_similarities) / len(tv_similarities)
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
                        "Karşılaştırılan market ailesi": len(family_similarities),
                        "Profil benzerliği %": similarity,
                        "TV benzerliği % (eski)": tv_similarity,
                        "Olasılık farkı %": 1.0 - similarity,
                        "_event_id": str(match.get("event_id", "")),
                        "_markets": match.get("markets", {}),
                        "_market_odds": {
                            label: (
                                match.get("markets", {}).get(identity, {}).get("price")
                                if match.get("markets", {}).get(identity) is not None
                                else None
                            )
                            for identity, label in reference_market_columns.items()
                        },
                    })

                # Rank strictly by the unmodified odds-profile similarity.
                # Historical final scores are displayed as outcomes only.
                comparison_rows.sort(
                    key=lambda row: row["Profil benzerliği %"],
                    reverse=True,
                )
                st.caption(
                    f"Referans: {selected_fixture.get('home_team')} – {selected_fixture.get('away_team')} · "
                    f"{len(reference_profile):,} normalize edilebilir market · "
                    f"{len(comparison_rows):,} tamamlanmış tarihsel maç."
                )
                st.caption(
                    "Aynı market, dönem, çizgi ve sonuç seçenekleri eşleştirilir; açılış ve kapanış ayrı incelenir. "
                    "V2 benzerliği Jensen-Shannon uzaklığından hesaplanır. Aynı market + dönem ailesindeki "
                    "çizgiler önce ortalanır; market aileleri eşit ağırlık alır. Eski Total Variation "
                    "benzerliği de karşılaştırma için gösterilir. Sıralama yalnızca V2 oran benzerliğine "
                    "göredir; geçmiş maçların skorları sıralamayı etkilemez. Bu puan tahmin olasılığı değildir."
                )

                filter_a, filter_b, filter_c = st.columns(3)
                with filter_a:
                    league_values = sorted({str(r["Lig"]) for r in comparison_rows if r["Lig"] != "—"},
                                            key=str.casefold)
                    chosen_leagues = st.multiselect("Lig filtresi", league_values,
                                                    key="market_profile_leagues")
                with filter_b:
                    home_values = sorted({str(r["Ev sahibi"]) for r in comparison_rows},
                                         key=str.casefold)
                    chosen_home = st.selectbox("Ev sahibi filtresi", ["Tümü"] + home_values,
                                               key="market_profile_home")
                with filter_c:
                    away_values = sorted({str(r["Deplasman"]) for r in comparison_rows},
                                         key=str.casefold)
                    chosen_away = st.selectbox("Deplasman filtresi", ["Tümü"] + away_values,
                                               key="market_profile_away")

                if chosen_leagues:
                    comparison_rows = [r for r in comparison_rows if r["Lig"] in chosen_leagues]
                if chosen_home != "Tümü":
                    comparison_rows = [r for r in comparison_rows if r["Ev sahibi"] == chosen_home]
                if chosen_away != "Tümü":
                    comparison_rows = [r for r in comparison_rows if r["Deplasman"] == chosen_away]

                if comparison_rows:
                    st.markdown("##### En yakın geçmiş maçların skor dağılımı")
                    score_sample_size = st.selectbox(
                        "Skor dağılımı için en yakın maç sayısı",
                        [10, 20, 50, 100],
                        index=1,
                        key="market_profile_score_sample_size_v2",
                    )
                    nearest_rows = comparison_rows[:score_sample_size]
                    score_counts = defaultdict(int)
                    for item in nearest_rows:
                        score_counts[item["MS Skoru"]] += 1
                    score_rows = [
                        {
                            "Maç sonu skoru": score,
                            "Adet": count,
                            "Örneklem içindeki pay %": count / len(nearest_rows),
                        }
                        for score, count in sorted(
                            score_counts.items(),
                            key=lambda pair: (-pair[1], pair[0]),
                        )
                    ]
                    st.caption(
                        f"En yakın {len(nearest_rows)} tarihsel maçın skor dağılımı. "
                        "Bu tablo sıralamayı değiştirmez ve gelecek maç için tahmin olasılığı değildir."
                    )
                    st.dataframe(
                        __import__("pandas").DataFrame(score_rows).style.format(
                            {"Örneklem içindeki pay %": "{:.1%}"}
                        ),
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
                        "Market ailesi": row["Karşılaştırılan market ailesi"],
                        "Profil benzerliği % (V2)": row["Profil benzerliği %"],
                        "TV benzerliği % (eski)": row["TV benzerliği % (eski)"],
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
                            "Profil benzerliği % (V2)": "{:.1%}",
                            "TV benzerliği % (eski)": "{:.1%}",
                            "Olasılık farkı %": "{:.1%}",
                        }),
                        use_container_width=True, hide_index=True, height=560,
                    )
                else:
                    st.info("Bu filtrelerle yeterli ortak market kapsamına sahip tamamlanmış maç bulunamadı.")
        else:
            reference_profile = {}
            st.info("Karşılaştırma için önce yukarıdan bir referans maç seçip oranlarını yükle.")

        st.caption(
            f"Arşiv taraması: {market_stats.get('events_seen', 0):,} maç · "
            f"İndekse alınan: {market_stats.get('indexed', 0):,} maç · "
            f"Toplam açılış/kapanış pazar seçimi: {market_stats.get('market_selections', 0):,}. "
            "Yalnızca aynı market yapısı ve sonuç seçenekleri karşılaştırılır."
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
