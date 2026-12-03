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

PREDICTION_TOLERANCE = 0.05  # 5% two-sided relative odds tolerance; used for score weights, not ranking
PREDICTION_ANALOG_COUNT = 10  # Number of formula-ranked historical analogs screened by the 5% odds tolerance
PREDICTION_TOLERANCE_MIN_MATCH_RATIO = 0.0  # Show the selected historical score regardless of tolerance-hit ratio
PREDICTION_MIN_COVERAGE = 0.0  # coverage is diagnostic only; at least one shared selection is required
PREDICTION_TOLERANCE_MIN_ODDS = 1.10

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


def _predict_scores(current_markets, exclude_event_id=None, target_date=None, method="raw_relative"):
    """Rank prior archived matches using the shared, tested similarity formulas."""
    from datetime import datetime, timezone
    from math import ceil
    from prediction_similarity import compare_market_sets, rank_key

    allowed_methods = {"raw_relative", "family_relative", "family_js", "family_js_penalty"}
    if method not in allowed_methods:
        method = "raw_relative"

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

    cutoff = _parse_dt(target_date)
    if cutoff is None:
        return []

    history, _stats = backend.historical_market_index()
    reference = {
        identity: price
        for identity, item in (current_markets or {}).items()
        if (price := _odds_decimal(item.get("price"))) is not None
    }
    total = len(reference)
    if not total:
        return []
    min_common = max(1, ceil(total * PREDICTION_MIN_COVERAGE))

    candidates = []
    for entry in history:
        if exclude_event_id is not None and str(entry.get("event_id")) == str(exclude_event_id):
            continue
        candidate_date = _parse_dt(entry.get("date"))
        if candidate_date is None or candidate_date >= cutoff:
            continue
        if entry.get("home_score") is None or entry.get("away_score") is None:
            continue

        metrics = compare_market_sets(reference, entry["markets"])
        if metrics is None or metrics["common"] < min_common:
            continue

        # Tolerance is a display diagnostic only; it does not rank candidates.
        within = 0
        for identity, ref_price in reference.items():
            previous = entry["markets"].get(identity)
            if previous is None:
                continue
            price = _odds_decimal(previous.get("price"))
            if price is not None and abs(float(price / ref_price) - 1.0) <= PREDICTION_TOLERANCE:
                within += 1

        candidates.append({
            "pct": within / metrics["common"] * 100.0,
            "coverage": metrics["coverage"] * 100.0,
            "adjusted_pct": within / total * 100.0,
            "matched": within,
            "exact": metrics["exact"],
            "within": within,
            "common": metrics["common"],
            "target_market_count": metrics["total"],
            "candidate_market_count": metrics["candidate_total"],
            "mean_relative_difference": metrics["mean_log_error"],
            "median_relative_difference": metrics["mean_log_error"],
            "mean_absolute_odds_difference": metrics["mean_absolute_odds_difference"],
            "family_coverage": metrics["family_coverage"] * 100.0,
            "candidate_coverage": metrics["candidate_coverage"] * 100.0,
            "candidate_family_coverage": metrics["candidate_family_coverage"] * 100.0,
            "js_family_coverage": metrics["js_family_coverage"] * 100.0,
            "candidate_js_family_coverage": metrics["candidate_js_family_coverage"] * 100.0,
            "js_eligible_families": metrics["js_eligible_families"],
            "js_comparable_families": metrics["js_comparable_families"],
            "candidate_js_eligible_families": metrics["candidate_js_eligible_families"],
            "family_mean_relative_difference": metrics["family_mean_log_error"],
            "family_js_distance": metrics["family_js_distance"],
            "family_js_penalty_score": metrics["family_js_penalty_score"],
            "entry": entry,
        })

    candidates.sort(key=lambda c: str(c["entry"].get("date") or ""), reverse=True)
    candidates.sort(key=lambda c: rank_key({
        "mean_log_error": c["mean_relative_difference"],
        "family_mean_log_error": c["family_mean_relative_difference"],
        "family_js_distance": c["family_js_distance"],
        "family_js_penalty_score": c["family_js_penalty_score"],
        "coverage": c["coverage"] / 100.0,
        "family_coverage": c["family_coverage"] / 100.0,
        "js_family_coverage": c["js_family_coverage"] / 100.0,
        "exact": c["exact"],
        "common": c["common"],
    }, method))
    return candidates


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
        # Keep raw market prices available on demand, but collapsed to avoid clutter.
        with st.expander(f"Pazar oranları ve seçimleri · {len(current_rows)} kayıt", expanded=False):
            if current_rows:
                st.dataframe(current_rows, use_container_width=True, hide_index=True)
                st.caption("Kaynak: BSD consensus. Her satır bir pazar + seçim + varsa çizgi/periyot kombinasyonudur.")
            else:
                st.warning("Bu maç için arşivde karşılaştırılabilir pazar oranı bulunamadı.")
        st.markdown("##### Tahmin skor · üç formülün karşılaştırması")
        if current_markets:
            _prediction_methods = {
                "raw_relative": "Mevcut · raw_relative",
                "family_relative": "Family Relative",
                "family_js": "Family JS · deneysel",
            }
            _method_descriptions = {
                "raw_relative": "Ortak seçimlerde mutlak log-oran uzaklığının ortalaması; oran artışı ve azalışı simetriktir.",
                "family_relative": "Her pazar ailesindeki ortak seçimlerin log-oran uzaklığı ortalaması; aileler eşit ağırlıklıdır.",
                "family_js": "Eksiksiz ve aynı sonuç kümesine sahip pazar ailelerinin marjdan arındırılmış olasılık dağılımları arasındaki normalize Jensen–Shannon uzaklığı.",
            }
            st.caption(
                "Üç formülün her biri kendi mesafe sıralamasına göre en yakın iki geçmiş maçı gösterir. "
                "Kapsama oranları ayrı teşhis bilgileridir; aday elemez ve sıralamayı etkilemez. "
                "Geçmiş skorlar sıralamaya dahil edilmez; %5 tolerans ilk 10 analog içinden en çok eşleşen ilk iki maçı seçmek için kullanılır."
            )
            _market_fingerprint = tuple(sorted(
                (str(identity), str(_odds_decimal(item.get("price"))))
                for identity, item in current_markets.items()
            ))
            _predict_key = (
                str(selected_fixture.get("id")),
                _market_fingerprint,
                PREDICTION_TOLERANCE,
                PREDICTION_TOLERANCE_MIN_MATCH_RATIO,
                PREDICTION_MIN_COVERAGE,
                str(selected_fixture.get("date") or ""),
                tuple(_prediction_methods),
                "three-formulas-distance-only-top10-tolerance-top2-v6",
            )
            if st.session_state.get("prediction_cache_key") != _predict_key:
                _results_by_method = {}
                for _method in _prediction_methods:
                    _results_by_method[_method] = _predict_scores(
                        current_markets,
                        exclude_event_id=selected_fixture.get("id"),
                        target_date=selected_fixture.get("date"),
                        method=_method,
                    )
                st.session_state["prediction_cache"] = _results_by_method
                st.session_state["prediction_cache_key"] = _predict_key
            _results_by_method = st.session_state.get("prediction_cache") or {}
            # Preserve the original score-distribution model: use all raw-relative ranked candidates.
            _all_matches = _results_by_method.get("raw_relative") or []

            def _goal_text(value):
                try:
                    return str(int(float(value)))
                except (TypeError, ValueError):
                    return "?"

            _comparison_rows = []
            for _method, _label in _prediction_methods.items():
                _method_matches = (_results_by_method.get(_method) or [])[:2]
                for _rank, _candidate in enumerate(_method_matches, start=1):
                    _entry = _candidate["entry"]
                    if _method == "raw_relative":
                        _value = _candidate["mean_relative_difference"]
                    elif _method == "family_relative":
                        _value = _candidate["family_mean_relative_difference"]
                    elif _method == "family_js":
                        _value = _candidate["family_js_distance"]

                    _formula_distance = f"{_value:.4f}" if _value != float("inf") else "—"
                    _comparison_rows.append({
                        "Formül": _label,
                        "Sıra": _rank,
                        "Tahmin skor": (
                            f"{_goal_text(_entry.get('home_score'))}–{_goal_text(_entry.get('away_score'))}"
                            if _candidate["common"] > 0
                            and _candidate["within"] / _candidate["common"] >= PREDICTION_TOLERANCE_MIN_MATCH_RATIO
                            else "Tolerans dışı"
                        ),
                        "Formül uzaklığı": _formula_distance,
                        "Eşleşme %": f"{_candidate['pct']:.1f}%",
                        "Hedef pazar kapsama %": f"{_candidate['coverage']:.1f}%",
                        "Geçmiş pazar kapsama %": f"{_candidate['candidate_coverage']:.1f}%",
                        "Hedef aile kapsama %": f"{_candidate['family_coverage']:.1f}%",
                        "Geçmiş aile kapsama %": f"{_candidate['candidate_family_coverage']:.1f}%",
                        "Hedef JS aile kapsama %": f"{_candidate['js_family_coverage']:.1f}%",
                        "Geçmiş JS aile kapsama %": f"{_candidate['candidate_js_family_coverage']:.1f}%",
                        "Ortak / hedef seçim": f"{_candidate['common']}/{_candidate['target_market_count']}",
                        "Düzeltilmiş eşleşme %": f"{_candidate['adjusted_pct']:.1f}%",
                        f"%{PREDICTION_TOLERANCE * 100:.2f} tolerans içindeki seçim": f"{_candidate['within']}/{_candidate['common']}",
                        "Geçmiş karşılaşma": f"{_entry.get('home_team') or '—'} – {_entry.get('away_team') or '—'}",
                        "Tarih": _entry.get("date") or "—",
                        "Lig": _league_label(_entry) or "—",
                    })
            if not _comparison_rows:
                st.info(
                    "Üç formülde de ortak pazarı olan ve skoru bilinen geçmiş maç bulunamadı."
                )
            else:
                st.dataframe(_comparison_rows, use_container_width=True, hide_index=True)

                st.markdown("##### İlk 10 analog içinde %5 toleransa en çok uyan ilk 2 maç")
                st.caption(
                    f"Her formülün kendi benzerlik sıralamasındaki ilk {PREDICTION_ANALOG_COUNT} geçmiş maç değerlendirilir. "
                    "Bu 10 maç, ortak market seçimlerinde referans oranının ±%5 bandına giren seçim sayısına göre yeniden sıralanır. "
                    "En yüksek sayıya sahip ilk 2 maç listelenir; eşitlikte ilk benzerlik sırası korunur. "
                    "Skor ortalaması veya ağırlıklı skor tahmini hesaplanmaz."
                )
                _tolerance_rows = []
                for _method, _label in _prediction_methods.items():
                    _top_analogs = (_results_by_method.get(_method) or [])[:PREDICTION_ANALOG_COUNT]
                    _ranked_by_tolerance = sorted(
                        enumerate(_top_analogs, start=1),
                        key=lambda pair: (-int(pair[1].get("within") or 0), pair[0]),
                    )
                    for _position, (_similarity_rank, _analog) in enumerate(_ranked_by_tolerance[:2], start=1):
                        _entry = _analog["entry"]
                        _tolerance_rows.append({
                            "Formül": _label,
                            "Tolerans sırası": _position,
                            "İlk 10 içindeki benzerlik sırası": _similarity_rank,
                            "%5 tolerans içindeki seçim": f"{_analog['within']}/{_analog['common']}",
                            "Geçmiş karşılaşma": f"{_entry.get('home_team') or '—'} – {_entry.get('away_team') or '—'}",
                            "Tarih": _entry.get("date") or "—",
                            "Lig": _league_label(_entry) or "—",
                            "Geçmiş skor": f"{_goal_text(_entry.get('home_score'))}–{_goal_text(_entry.get('away_score'))}",
                        })
                if _tolerance_rows:
                    st.dataframe(_tolerance_rows, use_container_width=True, hide_index=True)
                else:
                    st.info("İlk 10 analog içinde %5 toleransa uyan geçmiş maç bulunamadı.")
                st.caption(
                    "Tolerans karşılaştırması iki yönlü relatif oran farkıdır: |geçmiş oran / referans oran − 1| ≤ 0.05. "
                    "Bu tablo yalnızca ilk 10 benzer adayı kendi içinde tolerans eşleşme sayısına göre sıralar; "
                    "benzerlik formüllerinin asıl sıralamasını değiştirmez."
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
                    "Sıralama seçilen formülün mesafesine göre yapılır; %5 tolerans yalnızca ağırlıklı skor tahmininde kullanılır. "
                    f"Oranlar {len(current_markets)} pazar kimliğinde, 0.001 hassasiyetinde karşılaştırılır. "
                    f"%{PREDICTION_TOLERANCE * 100:.2f} tolerans içindeki pazar sayısı ayrıca gösterilir. "
                    "Yalnızca referans maçın başlama saatinden önce oynanmış, en az bir ortak pazar seçimi bulunan "
                    "ve tam zaman skoru bilinen maçlar aday sayılır. Kapsama bir eleme koşulu değildir."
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
                    "5% tolerans içindeki seçim": f"{item.get('within_tolerance_selections', 0)}/{item['matched_selections']}",
                    "5% eşleşme": f"{item.get('tolerance_match_pct', 0.0):.1f}%",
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
            "Sıralama eski sistemdeki benzerlik puanına ve eşleşen seçim sayısına göre yapılır. "
            "%5 tolerans sütunları yalnızca bilgi amaçlıdır; sıralamayı etkilemez."
        )


comparison_rows = []  # Shared results for the dedicated JS similarity section.

with st.container(border=True):
    st.markdown("#### 05 · Tüm pazarlar oran tablosu")
    st.caption(
        "Seçilen maçın market olasılık profili, arşivdeki tamamlanmış maçların profilleriyle karşılaştırılır. "
        "Eski rakam-permütasyon ve son-hane kuralları bu bölümden kaldırılmıştır."
    )
    blind_test_mode = False
    if selected_fixture and selected_fixture.get("archive_type") == "historical":
        blind_test_mode = st.checkbox(
            "KÖR TEST: Hedef maçın skorunu analizden tamamen gizle",
            value=False,
            key="market_profile_blind_test_v1",
            help=(
                "Açıldığında hedef maçın skor alanları analiz katmanına aktarılmaz. "
                "Retrospektif formül kapatılır; sıralama yalnızca açılış market oranlarıyla yapılır."
            ),
        )
        if blind_test_mode:
            st.success(
                "KÖR TEST AKTİF: Hedef maçın skoru sıralama, formül, önbellek anahtarı "
                "ve JS karşılaştırma çıktısına dahil edilmiyor."
            )
    else:
        st.caption("Kör test için arşivden tamamlanmış tarihsel bir maç seç.")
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
                if blind_test_mode:
                    # Keep only pre-match market data and kickoff metadata.
                    # Target result/status fields are deliberately discarded here.
                    reference_match = {
                        "markets": reference_prices,
                        "date": reference_match.get("date"),
                    }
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
            # Validated system uses opening odds only; closing prices are excluded.
            selected_price_type = "opening"
            reference_profile = _build_profile(reference_prices, selected_price_type)
            reference_market_columns = {}
            for identity, item in reference_prices.items():
                identity = str(identity)
                if not identity.endswith("::closing"):
                    reference_market_columns[identity] = _market_column_label(identity, item)

            if not reference_profile:
                st.warning("Referans maçta açılış oranlarından normalize edilebilecek en az iki sonuçlu market bulunamadı.")
            else:
                import math
                from datetime import datetime, timezone

                MIN_COMMON_PROFILE_RATIO = 0.50
                MIN_PROFILE_COVERAGE = 0.75
                COMPLETED_STATUSES = {"finished", "complete", "completed", "ended", "ft", "full_time"}

                def _profile_datetime(value):
                    if value in (None, ""):
                        return None
                    try:
                        parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
                    except (TypeError, ValueError):
                        return None
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    return parsed.astimezone(timezone.utc)

                target_date_value = (
                    selected_fixture.get("date")
                    or (reference_match.get("date") if reference_match else None)
                )
                target_cutoff = _profile_datetime(target_date_value)
                if target_cutoff is None:
                    st.warning("Referans maçın geçerli tarihi bulunamadığı için kronolojik karşılaştırma yapılamıyor.")

                if blind_test_mode:
                    # Do not read target status or target score in blind-test mode.
                    target_status = ""
                    target_home_score = None
                    target_away_score = None
                    retrospective_mode = False
                else:
                    target_status = str(
                        (reference_match or {}).get("status")
                        or selected_fixture.get("status")
                        or ""
                    ).strip().lower()
                    target_home_score = (reference_match or {}).get("home_score")
                    target_away_score = (reference_match or {}).get("away_score")
                    retrospective_mode = bool(
                        selected_fixture.get("archive_type") == "historical"
                        and target_status in COMPLETED_STATUSES
                        and target_home_score is not None
                        and target_away_score is not None
                    )

                # Cache the expensive archive-wide comparison for this reference
                # fixture. Streamlit reruns caused by filters reuse the computed rows.
                reference_signature = tuple(
                    (
                        key,
                        tuple(sorted((outcome, round(float(prob), 10))
                                     for outcome, prob in probabilities.items()))
                    )
                    for key, probabilities in sorted(reference_profile.items())
                )
                comparison_cache_key = (
                    str(selected_fixture.get("id")),
                    str(target_date_value),
                    "BLIND" if blind_test_mode else str(target_home_score),
                    "BLIND" if blind_test_mode else str(target_away_score),
                    blind_test_mode,
                    retrospective_mode,
                    reference_signature,
                    len(market_matches),
                )

                if st.session_state.get("market_profile_comparison_cache_key") == comparison_cache_key:
                    comparison_rows = st.session_state.get("market_profile_comparison_cache", [])
                elif target_cutoff is not None:
                    min_common = max(
                        1,
                        int(math.ceil(len(reference_profile) * MIN_COMMON_PROFILE_RATIO))
                    )

                    for match in market_matches:
                        if str(match.get("event_id", "")) == reference_fixture_id:
                            continue

                        candidate_status = str(match.get("status") or "").strip().lower()
                        if candidate_status not in COMPLETED_STATUSES:
                            continue
                        if match.get("home_score") is None or match.get("away_score") is None:
                            continue

                        candidate_date = _profile_datetime(match.get("date"))
                        # No future leakage: only matches completed before the target kickoff.
                        if candidate_date is None or candidate_date >= target_cutoff:
                            continue

                        candidate_profile = _build_profile(match.get("markets", {}), selected_price_type)
                        common = [
                            key for key, ref in reference_profile.items()
                            if key in candidate_profile
                            and set(ref) == set(candidate_profile[key])
                        ]
                        if len(common) < min_common:
                            continue

                        coverage = len(common) / len(reference_profile)
                        if coverage < MIN_PROFILE_COVERAGE:
                            continue

                        profile_similarities = []
                        family_similarities = defaultdict(list)
                        tv_similarities = []

                        for key in common:
                            ref = reference_profile[key]
                            candidate = candidate_profile[key]
                            profile_similarities.append(_js_similarity(ref, candidate))
                            family_key = (key[0], key[1])
                            family_similarities[family_key].append(
                                _js_similarity(ref, candidate)
                            )
                            tv_distance = 0.5 * sum(
                                abs(ref[outcome] - candidate[outcome]) for outcome in ref
                            )
                            tv_similarities.append(1.0 - tv_distance)

                        js_a = sum(profile_similarities) / len(profile_similarities)
                        family_scores = [
                            sum(values) / len(values)
                            for values in family_similarities.values()
                        ]
                        js_b = sum(family_scores) / len(family_scores)
                        js_mean = (js_a + js_b) / 2.0
                        coverage_pct = coverage
                        pre_match_score = 0.95 * js_mean + 0.05 * coverage_pct
                        tv_similarity = sum(tv_similarities) / len(tv_similarities)

                        score_distance = None
                        score_similarity = None
                        final_score = None
                        if retrospective_mode:
                            score_distance = (
                                abs(float(match["home_score"]) - float(target_home_score))
                                + abs(float(match["away_score"]) - float(target_away_score))
                            )
                            score_similarity = math.exp(-0.50 * score_distance)
                            final_score = (
                                0.775 * js_mean
                                + 0.05 * coverage_pct
                                + 0.175 * score_similarity
                            )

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
                            "Market kapsamı %": coverage_pct,
                            "Karşılaştırılan market ailesi": len(family_similarities),
                            "JS A %": js_a,
                            "JS B %": js_b,
                            "Profil benzerliği %": js_mean,
                            "Maç öncesi puan": pre_match_score,
                            "Skor uzaklığı": score_distance,
                            "Skor benzerliği": score_similarity,
                            "Retrospektif puan": final_score,
                            "TV benzerliği % (eski)": tv_similarity,
                            "Olasılık farkı %": 1.0 - js_mean,
                            "_event_id": str(match.get("event_id", "")),
                            "_market_map": match.get("markets", {}),
                        })

                    if retrospective_mode:
                        comparison_rows.sort(
                            key=lambda row: (
                                row["Retrospektif puan"],
                                row["Ortak market"],
                                row["Tarih"],
                            ),
                            reverse=True,
                        )
                    else:
                        comparison_rows.sort(
                            key=lambda row: (
                                row["Maç öncesi puan"],
                                row["Ortak market"],
                                row["Tarih"],
                            ),
                            reverse=True,
                        )

                    st.session_state["market_profile_comparison_cache"] = comparison_rows
                    st.session_state["market_profile_comparison_cache_key"] = comparison_cache_key

                # Only materialize individual odds cells for the 500 rows shown.
                # The full archive remains in compact arrays, not duplicated dicts.
                for _row in comparison_rows[:500]:
                    _market_map = _row.get("_market_map", {})
                    _row["_market_odds"] = {
                        label: (
                            _market_map.get(identity, {}).get("price")
                            if _market_map.get(identity) is not None
                            else None
                        )
                        for identity, label in reference_market_columns.items()
                    }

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
                    }
                    display_row.update(row["_market_odds"])
                    display_rows.append(display_row)
                if display_rows:
                    import pandas as pd
                    frame = pd.DataFrame(display_rows)
                    st.dataframe(
                        frame,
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


with st.container(border=True):
    st.markdown("#### 06 · Market dağılımı benzerliği (JS A / JS B)")
    st.caption(
        "Bu bölüm, 04. bölümdeki %5 oran toleransı eşleştirmesinden ayrıdır. "
        "Yalnızca açılış oranları kullanılır; aynı market, periyot, çizgi, push ve eksiksiz sonuç kümesine sahip profiller karşılaştırılır."
    )
    st.markdown(
        "**JS A – Profil Bazlı Benzerlik:** Her ortak market profilinin Jensen–Shannon benzerliği hesaplanır ve profiller eşit ağırlıkla ortalanır.  \n"
        "**JS B – Market Ailesi Dengeli Benzerlik:** Önce aynı market + periyot ailesindeki profiller ortalanır, ardından aileler eşit ağırlıkla ortalanır.  \n"
        "**Profil Benzerliği:** JS A ve JS B değerlerinin aritmetik ortalamasıdır."
    )
    st.caption(
        "Maç öncesi puan = %95 profil benzerliği + %5 market kapsamı. "
        "Referans maç tamamlanmış tarihsel bir maçsa retrospektif puan = %77,5 profil benzerliği + %5 kapsam + %17,5 skor benzerliği. "
        "Kör testte hedef skor analizden çıkarılır ve yalnızca maç öncesi yöntemler kullanılabilir."
    )
    if comparison_rows:
        import pandas as pd
        st.caption(
            f"Referans: {selected_fixture.get('home_team')} – {selected_fixture.get('away_team')} · "
            f"{len(reference_profile):,} açılış market profili · {len(comparison_rows):,} uygun tarihsel maç."
        )
        if blind_test_mode:
            st.success(
                "KÖR TEST: Hedef maçın gerçekleşmiş skoru bu analizde okunmuyor. "
                "Retrospektif formül devre dışı; sıralama yalnızca maç öncesi market verileriyle yapılıyor."
            )
        elif retrospective_mode:
            st.info(
                "RETROSPEKTİF MOD: Referans maçın gerçekleşmiş skoru biliniyor. "
                "Sıralama 77,5% JS + 5% kapsam + 17,5% skor benzerliği ile yapılır. "
                "Bu mod yalnızca geçmiş maç analizi içindir; maç öncesi tahmin değildir."
            )
        else:
            st.caption(
                "MAÇ ÖNCESİ MOD: Sıralama yalnızca açılış oranlarından hesaplanır: "
                "95% JS + 5% market kapsamı. Geçmiş maç skorları sıralamaya dahil edilmez."
            )
        st.caption(
            "JS, profil bazında ortalama benzerlik (A) ile market + periyot ailesi dengeli "
            "benzerliğin (B) ortalamasıdır. Yalnızca aynı market, periyot, çizgi, push ve eksiksiz "
            "sonuç kümesi karşılaştırılır. En az 50% ortak profil ve en az 75% hedef kapsamı gerekir. "
            "Yalnızca hedef maçtan önceki tamamlanmış maçlar değerlendirilir."
        )

        filter_a, filter_b, filter_c = st.columns(3)
        with filter_a:
            league_values = sorted(
                {str(row["Lig"]) for row in comparison_rows if row["Lig"] != "—"},
                key=str.casefold,
            )
            chosen_leagues = st.multiselect(
                "Lig filtresi", league_values, key="market_profile_leagues"
            )
        with filter_b:
            home_values = sorted(
                {str(row["Ev sahibi"]) for row in comparison_rows}, key=str.casefold
            )
            chosen_home = st.selectbox(
                "Ev sahibi filtresi", ["Tümü"] + home_values, key="market_profile_home"
            )
        with filter_c:
            away_values = sorted(
                {str(row["Deplasman"]) for row in comparison_rows}, key=str.casefold
            )
            chosen_away = st.selectbox(
                "Deplasman filtresi", ["Tümü"] + away_values, key="market_profile_away"
            )

        filtered_comparison_rows = comparison_rows
        if chosen_leagues:
            filtered_comparison_rows = [
                row for row in filtered_comparison_rows if row["Lig"] in chosen_leagues
            ]
        if chosen_home != "Tümü":
            filtered_comparison_rows = [
                row for row in filtered_comparison_rows if row["Ev sahibi"] == chosen_home
            ]
        if chosen_away != "Tümü":
            filtered_comparison_rows = [
                row for row in filtered_comparison_rows if row["Deplasman"] == chosen_away
            ]
        st.caption(
            f"Filtre sonucu: {len(filtered_comparison_rows):,} / {len(comparison_rows):,} maç"
        )

        if filtered_comparison_rows:
            st.markdown("##### Analiz yöntemini seç")
            analysis_options = {
                "JS A · Profil bazlı": "JS A %",
                "JS B · Market ailesi dengeli": "JS B %",
                "JS ortalaması · A + B": "Profil benzerliği %",
                "Maç öncesi formül": "Maç öncesi puan",
            }
            if retrospective_mode:
                analysis_options["Retrospektif formül"] = "Retrospektif puan"

            default_analysis = (
                "Retrospektif formül" if retrospective_mode else "Maç öncesi formül"
            )
            selected_analysis = st.selectbox(
                "Sıralama ve skor dağılımı hangi yönteme göre hesaplansın?",
                list(analysis_options),
                index=list(analysis_options).index(default_analysis),
                key="market_profile_analysis_method_v1",
            )
            selected_sort_column = analysis_options[selected_analysis]
            ranked_filtered_rows = sorted(
                filtered_comparison_rows,
                key=lambda row: (
                    row.get(selected_sort_column)
                    if row.get(selected_sort_column) is not None else -1.0,
                    row["Ortak market"],
                    row["Tarih"],
                ),
                reverse=True,
            )

            st.markdown(
                "##### Seçilen yöntemin formülü"
                if blind_test_mode
                else "##### Seçilen yöntemin formülü ve referans maç sonucu"
            )
            if selected_fixture.get("archive_type") == "historical" and not blind_test_mode:
                target_score_text = (
                    f"{target_home_score}–{target_away_score}"
                    if target_home_score is not None and target_away_score is not None
                    else "Arşivde skor yok"
                )
                st.metric("Referans maçın gerçekleşen skoru", target_score_text)
            if selected_analysis == "JS A · Profil bazlı":
                st.write("**Sıralama:** JS A = ortak profillerin Jensen–Shannon benzerliklerinin aritmetik ortalaması.")
                st.caption("JS A tek başına sıralama ölçütüdür; market kapsamı ayrıca raporlanır.")
            elif selected_analysis == "JS B · Market ailesi dengeli":
                st.write("**Sıralama:** JS B = önce her market + periyot ailesinin ortalaması, ardından aile ortalamalarının eşit ağırlıklı ortalaması.")
                st.caption("JS B tek başına sıralama ölçütüdür; market kapsamı ayrıca raporlanır.")
            elif selected_analysis == "JS ortalaması · A + B":
                st.latex(r"JS = \frac{JS_A + JS_B}{2}")
                st.caption("Sıralama JS A ve JS B'nin aritmetik ortalamasına göre yapılır.")
            elif selected_analysis == "Maç öncesi formül":
                st.latex(r"PreMatch = 0.95 \times JS + 0.05 \times Coverage")
                st.caption("Yalnızca açılış oranları kullanılır. Gerçekleşen skor sıralamaya dahil edilmez.")
            else:
                st.latex(r"Retrospektif = 0.775 \times JS + 0.05 \times Coverage + 0.175 \times ScoreSimilarity")
                st.latex(r"ScoreSimilarity = e^{-0.50d}, \quad d = |H_a-H_t| + |A_a-A_t|")
                st.caption("Bu formül yalnızca tamamlanmış referans maçlarda kullanılabilir; gerçekleşen skor benzerliğini sıralamaya katar ve gelecek maç tahmini değildir.")

            st.caption(
                f"Seçili yöntem: {selected_analysis}. Sıralama, skor dağılımı ve aşağıdaki tablo bu yönteme göre yenilendi."
            )
            st.markdown("##### En yakın geçmiş maçların skor dağılımı")
            score_sample_size = st.selectbox(
                "Skor dağılımı için en yakın maç sayısı",
                [10, 20, 50, 100],
                index=1,
                key="market_profile_score_sample_size_v2",
            )
            nearest_rows = ranked_filtered_rows[:score_sample_size]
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
                    score_counts.items(), key=lambda pair: (-pair[1], pair[0])
                )
            ]
            st.caption(
                f"İlk {len(nearest_rows)} sıralanmış tarihsel maçın gerçekleşmiş skor dağılımı. "
                + (
                    "Retrospektif modda skor benzerliği sıralamanın bir parçasıdır; bu sonuç gelecek maç tahmini değildir."
                    if retrospective_mode else
                    "Maç öncesi modda geçmiş aday skorları sıralamayı etkilemez; bu dağılım tahmin olasılığı değildir."
                )
            )
            st.dataframe(
                pd.DataFrame(score_rows).style.format(
                    {"Örneklem içindeki pay %": "{:.1%}"}
                ),
                use_container_width=True,
                hide_index=True,
            )

            js_display_rows = []
            for rank, row in enumerate(ranked_filtered_rows[:500], start=1):
                js_display_rows.append({
                    "Sıra": rank,
                    "Seçilen sıralama puanı %": row[selected_sort_column],
                    "Tarih": row["Tarih"],
                    "Lig": row["Lig"],
                    "Ev sahibi": row["Ev sahibi"],
                    "Deplasman": row["Deplasman"],
                    "MS skoru": row["MS Skoru"],
                    "Ortak market": row["Ortak market"],
                    "Referans market": row["Referans market"],
                    "Market kapsamı %": row["Market kapsamı %"],
                    "Market ailesi": row["Karşılaştırılan market ailesi"],
                    "JS A %": row["JS A %"],
                    "JS B %": row["JS B %"],
                    "Profil benzerliği %": row["Profil benzerliği %"],
                    "Maç öncesi puan": row["Maç öncesi puan"],
                    "Skor uzaklığı": row["Skor uzaklığı"],
                    "Skor benzerliği": row["Skor benzerliği"],
                    "Retrospektif puan": row["Retrospektif puan"],
                })
            js_frame = pd.DataFrame(js_display_rows)
            st.dataframe(
                js_frame.style.format({
                    "Market kapsamı %": "{:.1%}",
                    "JS A %": "{:.1%}",
                    "JS B %": "{:.1%}",
                    "Profil benzerliği %": "{:.1%}",
                    "Maç öncesi puan": "{:.1%}",
                    "Seçilen sıralama puanı %": "{:.1%}",
                    "Skor benzerliği": "{:.1%}",
                    "Retrospektif puan": "{:.1%}",
                }, na_rep="—"),
                use_container_width=True,
                hide_index=True,
                height=560,
            )
            st.caption(
                f"{len(comparison_rows):,} uygun tarihsel maç hesaplandı; tabloda seçilen yönteme göre sıralanmış "
                f"ilk {min(len(ranked_filtered_rows), 500):,} maç gösteriliyor. Puanlar tahmin olasılığı değildir."
            )
        else:
            st.info("Seçilen filtrelerle karşılaştırılabilir tarihsel maç bulunamadı.")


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
