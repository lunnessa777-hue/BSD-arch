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
    st.markdown("▦ Multi-market Similarity")
    st.divider()
    st.caption("PRIVATE DATA WORKSPACE")
    if st.button("ÇIKIŞ", use_container_width=True):
        st.session_state.clear()
        st.rerun()

st.markdown("### MATCH RESEARCH / ODDS COMPARISON")
st.title("Historical Match Finder")
st.caption("Bir maçı seç, mevcut tüm consensus pazarlarını geçmiş maçların açılış oranlarıyla karşılaştır ve benzerlik yüzdesine göre sırala.")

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
                st.session_state.pop("current_markets", None)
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
        st.warning(f"Yaklaşan arşivde {count:,} maç var (son güncelleme: {updated}); ancak eşleşme hem yaklaşan hem geçmiş maç arşivinde bulunamadı. Geçmiş arşiv kapsamı 28 Ekim 2026 tarihinden başlar.")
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
                markets = backend.get_archived_market_odds(selected["id"], selected.get("archive_type", "upcoming"))
                st.session_state["selected_fixture_id"] = selected["id"]
                st.session_state["selected_fixture"] = selected
                st.session_state["current_markets"] = markets
                st.session_state.pop("historical_results", None)
            except backend.BSDAPIError as exc:
                st.error(str(exc))

current_markets = st.session_state.get("current_markets")
selected_fixture = st.session_state.get("selected_fixture")
if current_markets is not None and selected_fixture:
    with st.container(border=True):
        st.markdown("#### 03 · Maçın mevcut pazarları")
        st.write(f"**{selected_fixture['home_team']} – {selected_fixture['away_team']}**")
        st.caption(f"{selected_fixture.get('date') or ''} · {selected_fixture.get('league') or ''} · {'Geçmiş arşiv / açılış oranları' if selected_fixture.get('archive_type') == 'historical' else 'Yaklaşan maç arşivi / güncel oranlar'}")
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
        if st.button("TÜM PAZARLARLA GEÇMİŞ MAÇLARI KARŞILAŞTIR  →", type="primary", use_container_width=True, disabled=not bool(current_markets)):
            with st.spinner("Tüm pazarlar tarihsel açılış oranlarıyla karşılaştırılıyor..."):
                ranked, stats = backend.rank_historical_market_matches(current_markets)
                st.session_state["historical_results"] = ranked
                st.session_state["historical_stats"] = stats
                st.session_state["searched_market_count"] = len(current_markets)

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
            dated_matches = [(item, match_date(item.get("date"))) for item in matches]
            available_dates = [match_day for _, match_day in dated_matches if match_day is not None]
            available_homes = sorted({str(item.get("home_team") or "").strip() for item in matches if item.get("home_team")}, key=str.casefold)

            filter_home_col, filter_date_col = st.columns([1, 2])
            with filter_home_col:
                selected_home_filter = st.selectbox("Ev sahibi filtresi", ["Tüm ev sahipleri"] + available_homes, key="historical_home_filter")
            with filter_date_col:
                if available_dates:
                    selected_date_range = st.date_input(
                        "Maç tarihi aralığı",
                        value=(min(available_dates), max(available_dates)),
                        key="historical_date_filter",
                    )
                else:
                    selected_date_range = ()

            if isinstance(selected_date_range, (tuple, list)) and len(selected_date_range) == 2:
                date_start, date_end = selected_date_range
            elif isinstance(selected_date_range, (tuple, list)) and len(selected_date_range) == 1:
                date_start = date_end = selected_date_range[0]
            else:
                date_start = date_end = None

            filtered_matches = []
            for item, match_day in dated_matches:
                if selected_home_filter != "Tüm ev sahipleri" and item.get("home_team") != selected_home_filter:
                    continue
                if date_start and (match_day is None or match_day < date_start):
                    continue
                if date_end and (match_day is None or match_day > date_end):
                    continue
                filtered_matches.append(item)

            st.caption(f"Filtre sonucu: {len(filtered_matches):,} / {len(matches):,} maç")
            table_rows = []
            for rank, item in enumerate(filtered_matches, start=1):
                score = "—"
                if item.get("home_score") is not None and item.get("away_score") is not None:
                    score = f"{item['home_score']}–{item['away_score']}"
                ht_score = "—"
                ht_home, ht_away = item.get("half_time_home_score"), item.get("half_time_away_score")
                if ht_home is not None and ht_away is not None:
                    ht_score = f"{ht_home}–{ht_away}"

                def result_code(home_goals, away_goals):
                    if home_goals is None or away_goals is None:
                        return None
                    if home_goals > away_goals:
                        return "1"
                    if home_goals < away_goals:
                        return "2"
                    return "X"

                ht_result = result_code(ht_home, ht_away)
                ft_result = result_code(item.get("home_score"), item.get("away_score"))
                ht_ft = f"{ht_result}/{ft_result}" if ht_result and ft_result else "—"
                table_rows.append({
                    "Sıra": rank,
                    "Benzerlik": f"{item['similarity_pct']:.1f}%",
                    "Eşleşen seçim": f"{item['matched_selections']}/{item['total_selections']}",
                    "Pazar kapsamı": f"{item['coverage_pct']:.1f}%",
                    "Tarih": item.get("date") or "—",
                    "Lig": item.get("league") or "—",
                    "Ev sahibi": item.get("home_team") or "—",
                    "Deplasman": item.get("away_team") or "—",
                    "İY Skoru": ht_score,
                    "MS Skoru": score,
                    "HT/FT": ht_ft,
                })
            st.dataframe(table_rows, use_container_width=True, hide_index=True)
            if not filtered_matches:
                st.info("Seçilen ev sahibi ve tarih aralığında eşleşen geçmiş maç bulunamadı.")
        else:
            st.info("Arşivde karşılaştırılabilir geçmiş pazar oranı bulunamadı.")
        st.caption(
            f"Arşiv taraması: {stats.get('events_seen', 0):,} maç · "
            f"İndekse alınan: {stats.get('indexed', 0):,} maç · "
            f"Toplam açılış pazar seçimi: {stats.get('market_selections', 0):,}. "
            "Benzerlik; eşleşen seçimlerin oran farkı ve bulunmayan pazarların sıfır katkısı üzerinden hesaplanır."
        )


with st.container(border=True):
    st.markdown("#### 05 · Excel tarzı tüm pazarlar oran tablosu")
    st.caption("Arşivde bulunan tüm maçların açılış consensus oranları. Her maç bir satır, her pazar seçimi ayrı sütundur. Filtreler yalnızca arşivlenmiş veriler üzerinde çalışır.")
    with st.spinner("Arşivdeki tüm açılış oranları tabloya hazırlanıyor..."):
        market_matches, market_stats = backend.historical_market_index()

    if not market_matches:
        st.info("Açılış oranı bulunan geçmiş maç henüz indekslenmemiş.")
    else:
        market_labels = {}
        for match in market_matches:
            for identity, price_row in match.get("markets", {}).items():
                label_parts = [
                    str(price_row.get("market") or "Pazar"),
                    str(price_row.get("period") or "full_time"),
                ]
                if price_row.get("line") is not None:
                    label_parts.append(f"Çizgi {price_row['line']}")
                label_parts.append(str(price_row.get("outcome") or "Seçim"))
                label = " | ".join(label_parts)
                market_labels[identity] = label

        odds_columns = sorted(set(market_labels.values()), key=str.casefold)
        base_rows = []
        for match in market_matches:
            row = {
                "Tarih": match.get("date") or "—",
                "Lig": match.get("league") or "—",
                "Ev sahibi": match.get("home_team") or "—",
                "Deplasman": match.get("away_team") or "—",
                "İY Skoru": (
                    f"{match['half_time_home_score']}–{match['half_time_away_score']}"
                    if match.get("half_time_home_score") is not None and match.get("half_time_away_score") is not None else "—"
                ),
                "MS Skoru": (
                    f"{match['home_score']}–{match['away_score']}"
                    if match.get("home_score") is not None and match.get("away_score") is not None else "—"
                ),
            }
            row["_match_date"] = match_date(match.get("date"))
            for identity, price_row in match.get("markets", {}).items():
                row[market_labels[identity]] = round(float(price_row["price"]), 3)
            base_rows.append(row)

        filter_a, filter_b, filter_c = st.columns(3)
        with filter_a:
            table_home_options = sorted({r["Ev sahibi"] for r in base_rows if r["Ev sahibi"] != "—"}, key=str.casefold)
            table_home = st.multiselect("Ev sahibi", table_home_options, key="market_table_home")
        with filter_b:
            table_away_options = sorted({r["Deplasman"] for r in base_rows if r["Deplasman"] != "—"}, key=str.casefold)
            table_away = st.multiselect("Deplasman", table_away_options, key="market_table_away")
        with filter_c:
            table_league_options = sorted({r["Lig"] for r in base_rows if r["Lig"] != "—"}, key=str.casefold)
            table_leagues = st.multiselect("Lig", table_league_options, key="market_table_leagues")

        pin_col1, pin_col2 = st.columns(2)
        with pin_col1:
            pin_home_query = st.text_input(
                "Ev sahibi takımını ara ve sabitle",
                placeholder="Takım adını yaz...",
                key="market_table_pin_home",
                help="Eşleşen ev sahibi maçları tablonun en üstüne taşınır ve kırmızı arka planla vurgulanır.",
            ).strip().casefold()
        with pin_col2:
            pin_away_query = st.text_input(
                "Deplasman takımını ara ve sabitle",
                placeholder="Takım adını yaz...",
                key="market_table_pin_away",
                help="Eşleşen deplasman maçları tablonun en üstüne taşınır ve kırmızı arka planla vurgulanır.",
            ).strip().casefold()

        score_options = sorted({
            r["MS Skoru"] for r in base_rows if r["MS Skoru"] != "—"
        })
        selected_scores = st.multiselect(
            "MS skoru filtresi",
            score_options,
            key="market_table_scores",
            help="Bir veya birden fazla kesin maç sonu skorunu seçebilirsin.",
        )

        date_values = [r["_match_date"] for r in base_rows if r["_match_date"] is not None]
        date_col1, date_col2, date_col3 = st.columns([1, 1, 2])
        with date_col1:
            date_from = st.date_input("Başlangıç tarihi", value=min(date_values) if date_values else date.today(), key="market_table_date_from")
        with date_col2:
            date_to = st.date_input("Bitiş tarihi", value=max(date_values) if date_values else date.today(), key="market_table_date_to")
        with date_col3:
            selected_odds_filters = st.multiselect(
                "Filtrelenecek oran sütunları",
                odds_columns,
                default=[],
                key="market_table_odds_columns",
                help="Birden fazla pazar seçebilirsin. Seçtiğin her sütun için ayrı minimum ve maksimum oran belirlenir.",
            )

        odds_ranges = {}
        if selected_odds_filters:
            with st.expander(f"Seçilen {len(selected_odds_filters)} oran sütununun filtrelerini ayarla", expanded=True):
                st.caption("Bir maçın sonuçlarda kalması için seçtiğin her oran sütununun belirlediğin aralıkta değer taşıması gerekir. O sütunda oranı olmayan maçlar elenir.")
                for filter_index, odds_column in enumerate(selected_odds_filters):
                    st.markdown(f"**{odds_column}**")
                    min_col, max_col = st.columns(2)
                    safe_key = str(abs(hash(odds_column)))
                    with min_col:
                        lower = st.number_input(
                            "Minimum oran",
                            min_value=1.001,
                            value=1.001,
                            step=0.05,
                            key=f"market_odds_min_{safe_key}",
                        )
                    with max_col:
                        upper = st.number_input(
                            "Maksimum oran",
                            min_value=1.001,
                            value=100.0,
                            step=0.5,
                            key=f"market_odds_max_{safe_key}",
                        )
                    odds_ranges[odds_column] = (lower, upper)

        filtered_rows = []
        for row in base_rows:
            if table_home and row["Ev sahibi"] not in table_home:
                continue
            if table_away and row["Deplasman"] not in table_away:
                continue
            if table_leagues and row["Lig"] not in table_leagues:
                continue
            if selected_scores and row["MS Skoru"] not in selected_scores:
                continue
            match_day = row["_match_date"]
            if match_day and (match_day < date_from or match_day > date_to):
                continue
            invalid_range = False
            for odds_column, (lower, upper) in odds_ranges.items():
                if upper < lower:
                    invalid_range = True
                    break
                price = row.get(odds_column)
                if price is None or price < lower or price > upper:
                    break
            else:
                display_row = {k: v for k, v in row.items() if not k.startswith("_")}
                home_hit = bool(pin_home_query and pin_home_query in str(row["Ev sahibi"]).casefold())
                away_hit = bool(pin_away_query and pin_away_query in str(row["Deplasman"]).casefold())
                display_row["_pin_priority"] = 0 if (home_hit or away_hit) else 1
                display_row["_pinned"] = home_hit or away_hit
                filtered_rows.append(display_row)
                continue
            if invalid_range:
                continue

        filtered_rows.sort(key=lambda row: (row["_pin_priority"], row["Tarih"]), reverse=False)
        pinned_count = sum(1 for row in filtered_rows if row["_pinned"])
        visible_rows = [
            {k: v for k, v in row.items() if not k.startswith("_")}
            for row in filtered_rows
        ]

        st.caption(f"Filtre sonucu: {len(visible_rows):,} / {len(base_rows):,} maç · {len(odds_columns):,} farklı pazar seçimi sütunu · Sabitlenen: {pinned_count:,}")
        if any(upper < lower for lower, upper in odds_ranges.values()):
            st.warning("Bir veya daha fazla oran sütununda maksimum oran minimum orandan küçük olamaz.")
        else:
            import pandas as pd
            display_df = pd.DataFrame(visible_rows)
            if pinned_count:
                pinned_flags = [row["_pinned"] for row in filtered_rows]
                def highlight_pinned(row):
                    if pinned_flags[row.name]:
                        return ["background-color: #ff3b30; color: #000000; font-weight: 700"] * len(row)
                    return [""] * len(row)
                display_df = display_df.style.apply(highlight_pinned, axis=1)
            st.dataframe(display_df, use_container_width=True, hide_index=True, height=560)
            if visible_rows:
                csv_data = pd.DataFrame(visible_rows).to_csv(index=False).encode("utf-8-sig")
                st.download_button(
                    "FİLTRELENMİŞ TABLOYU CSV OLARAK İNDİR",
                    data=csv_data,
                    file_name="bsd_acilis_oranlari.csv",
                    mime="text/csv",
                )

st.divider()
st.markdown("#### Arşiv yönetimi")
if st.button("ARŞİV İNDEKSİNİ YENİLE"):
    with st.spinner("Arşiv dosyaları yeniden taranıyor..."):
        backend.historical_index.cache_clear()
        _, stats = backend.historical_index()
    st.success(f"İndeks yenilendi. {stats.get('indexed', 0):,} maç indekslendi.")
st.caption("BSD Analytics · Private archive · Consensus odds")
