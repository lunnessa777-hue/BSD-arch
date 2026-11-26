from __future__ import annotations

import hmac
import os
from pathlib import Path
from datetime import datetime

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

BSD_API_KEY = read_secret("BSD_API_KEY")
APP_PASSWORD = read_secret("BSD_APP_PASSWORD")
ARCHIVE_DIR = read_secret("BSD_ARCHIVE_DIR", "data/football")
os.environ["BSD_API_KEY"] = BSD_API_KEY
os.environ["BSD_ARCHIVE_DIR"] = ARCHIVE_DIR

import app as backend  # noqa: E402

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

if not APP_PASSWORD:
    st.error("BSD_APP_PASSWORD tanımlı değil. Streamlit uygulama ayarlarında Secrets bölümüne ekle.")
    st.stop()

if not st.session_state.get("authenticated", False):
    login_screen()
    st.stop()

with st.sidebar:
    st.markdown("## ⌁ BSD ANALYTICS")
    st.caption("FOOTBALL INTELLIGENCE")
    st.divider()
    st.markdown("**WORKSPACE**")
    st.markdown("⌕ Historical Match Finder")
    st.markdown("▦ Archive Explorer · Yakında")
    st.divider()
    st.caption("PRIVATE DATA WORKSPACE")
    if st.button("ÇIKIŞ", use_container_width=True):
        st.session_state.clear()
        st.rerun()

st.markdown("### MATCH RESEARCH / ODDS COMPARISON")
st.title("Historical Match Finder")
st.caption("Bir yaklaşan maçı bul, consensus 1X2 oranlarını al ve aynı oranlarla sonuçlanmış geçmiş maçları keşfet.")

with st.container(border=True):
    st.markdown("#### 01 · Karşılaştırılacak maç")
    left, right = st.columns(2)
    team_catalog = backend.archived_team_names()
    with left:
        home_name = st.text_input("EV SAHİBİ TAKIM", placeholder="Örn. Arsenal", key="home_team")
        home_q = backend.norm_name(home_name)
        home_options = [name for name in team_catalog if home_q and home_q in backend.norm_name(name)][:12]
        if home_options:
            home_pick = st.selectbox("Ev sahibi takım önerileri", ["— Yazdığım adı kullan —"] + home_options, key="home_team_suggestion")
            if home_pick != "— Yazdığım adı kullan —":
                home_name = home_pick
    with right:
        away_name = st.text_input("DEPLASMAN TAKIMI", placeholder="Örn. Chelsea", key="away_team")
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
                st.session_state["fixtures"] = backend.find_archived_fixtures(home_name.strip(), away_name.strip())
                st.session_state["fixture_search_done"] = True
                st.session_state.pop("selected_fixture_id", None)
                st.session_state.pop("current_odds", None)
                st.session_state.pop("historical_results", None)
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
        st.warning(f"Arşiv dosyası mevcut ({count:,} yaklaşan maç; son güncelleme: {updated}), ancak bu ev sahibi–deplasman eşleşmesi bulunamadı. Takım adlarını ve ev/deplasman sırasını kontrol et.")
        if manifest.get("events_truncated_by_cap"):
            st.info(f"Not: API toplam {manifest.get('events_total_from_api', count):,} maç döndürdü; güvenlik sınırı nedeniyle yalnızca ilk {count:,} maç arşivlendi.")
if fixtures:
    st.markdown("#### 02 · Arşivde bulunan maç")
    options = {
        f"{item['home_team']} – {item['away_team']}  |  {item.get('date') or 'Tarih belirtilmemiş'}  |  {item.get('league') or 'Lig belirtilmemiş'}  |  ID: {item['id']}": item
        for item in fixtures
    }
    labels = list(options)
    selected_label = st.selectbox("Bulunan karşılaşmalar", labels)
    selected = options[selected_label]
    if st.button("MAÇI SEÇ VE ORANLARI GETİR", type="primary"):
        with st.spinner("GitHub arşivindeki consensus oranları okunuyor..."):
            try:
                odds = backend.get_archived_consensus_1x2(selected["id"])
                st.session_state["selected_fixture_id"] = selected["id"]
                st.session_state["selected_fixture"] = selected
                st.session_state["current_odds"] = odds
                st.session_state.pop("historical_results", None)
            except backend.BSDAPIError as exc:
                st.error(str(exc))

current_odds = st.session_state.get("current_odds")
selected_fixture = st.session_state.get("selected_fixture")
if current_odds and selected_fixture:
    with st.container(border=True):
        st.markdown("#### 03 · Consensus 1X2 oranları")
        st.write(f"**{selected_fixture['home_team']} – {selected_fixture['away_team']}**")
        st.caption(f"{selected_fixture.get('date') or ''} · {selected_fixture.get('league') or ''} · {'Geçmiş arşiv' if selected_fixture.get('archive_type') == 'historical' else 'Yaklaşan maç arşivi'}")
        c1, c2, c3 = st.columns(3)
        c1.metric("1 · HOME", current_odds.get("home") or "—")
        c2.metric("X · DRAW", current_odds.get("draw") or "—")
        c3.metric("2 · AWAY", current_odds.get("away") or "—")
        st.caption("Geçmiş maçlarda arşivlenmiş kapanış consensus oranları; yaklaşan maçlarda arşivlenmiş güncel consensus oranları kullanılır.")
        if st.button("AYNI ORANLARI ARŞİVDE ARA  →", type="primary", use_container_width=True):
            prices = [backend.price_key(current_odds.get(k)) for k in ("home", "draw", "away")]
            if any(x is None for x in prices):
                st.error("BSD API geçerli üç adet 1X2 oranı döndürmedi.")
            else:
                with st.spinner("Tarihsel arşiv indeksinde eşleşme aranıyor..."):
                    index, stats = backend.historical_index()
                    matches = index.get(tuple(prices), [])
                    st.session_state["historical_results"] = matches
                    st.session_state["historical_stats"] = stats
                    st.session_state["searched_prices"] = prices

if "historical_results" in st.session_state:
    matches = st.session_state["historical_results"]
    stats = st.session_state.get("historical_stats", {})
    prices = st.session_state.get("searched_prices", [])
    with st.container(border=True):
        st.markdown("#### 04 · Geçmiş eşleşmeler")
        m1, m2 = st.columns([1, 3])
        m1.metric("Eşleşen maç", len(matches))
        m2.markdown("**Aranan oranlar:** " + " / ".join(prices))
        if matches:
            table_rows = []
            for item in matches:
                score = "—"
                if item.get("home_score") is not None and item.get("away_score") is not None:
                    score = f"{item['home_score']}–{item['away_score']}"
                table_rows.append({
                    "Tarih": item.get("date") or "—",
                    "Lig": item.get("league") or "—",
                    "Ev sahibi": item.get("home_team") or "—",
                    "Deplasman": item.get("away_team") or "—",
                    "1-X-2": " / ".join(f"{item['odds'][k]:.2f}" for k in ("home", "draw", "away")),
                    "Skor": score,
                })
            st.dataframe(table_rows, use_container_width=True, hide_index=True)
        else:
            st.info("Bu oran kombinasyonuyla arşivde eşleşen maç bulunamadı.")
        st.caption(
            f"Arşiv kapsamı: {stats.get('events_seen', 0):,} maç · "
            f"İndekse alınan: {stats.get('indexed', 0):,} maç. "
            "Tarihsel fiyat temeli: kapanış consensus 1X2."
        )

st.divider()
st.markdown("#### Arşiv yönetimi")
if st.button("ARŞİV İNDEKSİNİ YENİLE"):
    with st.spinner("Arşiv dosyaları yeniden taranıyor..."):
        backend.historical_index.cache_clear()
        _, stats = backend.historical_index()
    st.success(f"İndeks yenilendi. {stats.get('indexed', 0):,} maç indekslendi.")
st.caption("BSD Analytics · Private archive · Consensus odds")
