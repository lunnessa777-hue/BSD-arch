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


def _prediction_market_family(identity):
    """Match the backtest family definition: market + period + line."""
    import json

    try:
        parts = json.loads(identity)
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


def _prediction_js_distance(p, q):
    """Square-root Jensen-Shannon divergence normalized to [0, 1]."""
    from math import log, sqrt

    p_sum, q_sum = sum(p), sum(q)
    if p_sum <= 0 or q_sum <= 0 or len(p) != len(q):
        return None
    eps = 1e-15
    p = [max(eps, value / p_sum) for value in p]
    q = [max(eps, value / q_sum) for value in q]
    middle = [(a + b) / 2 for a, b in zip(p, q)]
    divergence = (
        sum(a * log(a / m) for a, m in zip(p, middle))
        + sum(b * log(b / m) for b, m in zip(q, middle))
    ) / (2 * log(2))
    return sqrt(max(0.0, divergence))


from functools import lru_cache as _lru_cache  # noqa: E402

_prediction_market_family = _lru_cache(maxsize=None)(_prediction_market_family)


# ─────────────────────────────────────────────────────────────────────────────
# BCSS · BSD Composite Similarity Score  (4 eski formülün yerine tek model)
#
#   BCSS = S_js × C_eff × Q_tol × lig_bonusu
#     S_js  : aile-ağırlıklı Jensen-Shannon uzaklığından türeyen benzerlik  (1 = aynı oran profili)
#     C_eff : etkin kapsama = (ağırlıklı aile kapsaması)^0.7 × (seçim kapsaması)^0.3
#     Q_tol : tolerans kalitesi = (1 − medyan göreli fark)^1.5 × (0.5 + 0.5 × dinamik tolerans içi oranı)
#
#   Skor olasılığı (katman 2, BCSS sıralı komşulardan):
#     ağırlık w = BCSS^γ × zaman çürümesi   (geçmiş skorlar sıralamaya KATILMAZ, sadece sonuç olarak okunur)
#     λ_ev, λ_dep = en yakın ~200 maçın ağırlıklı gol ortalaması
#     P(s) = %20 × (ilk K maçta ağırlıklı skor frekansı) + %80 × Poisson(λ_ev) · Poisson(λ_dep)
#   Neden Poisson yumuşatma? 20-50 komşunun ham skor frekansı çok gürültülüdür; sahte-arşiv testinde
#   genel skor dağılımından bile kötü çıktı. Yumuşatılmış model teorik tavana yaklaştı.
# ─────────────────────────────────────────────────────────────────────────────
PREDICTION_TOLERANCE_LOW = 0.012           # düşük oranlarda (≤ 1.50) göreli tolerans: %1.2
PREDICTION_TOLERANCE_HIGH = 0.035          # yüksek oranlarda (≥ 4.00) göreli tolerans: %3.5
PREDICTION_TOLERANCE_ODDS_LOW = 1.50
PREDICTION_TOLERANCE_ODDS_HIGH = 4.00
PREDICTION_MIN_COMMON = 5                  # aday en az 5 ortak pazar seçimi paylaşmalı
PREDICTION_MIN_SHARED_FAMILIES = 3         # ve en az 3 ortak pazar ailesi
PREDICTION_MIN_SAMPLE = 12                 # skor güveni için asgari örneklem (altı uyarılır)
PREDICTION_TIME_HALF_LIFE_DAYS = 45.0      # zaman çürümesi yarı ömrü (0 = kapalı)
PREDICTION_LEAGUE_BONUS = 0.05             # aynı lig için BCSS çarpanı (+%5)
PREDICTION_SHARPNESS = 2.0                 # skor ağırlığı = BCSS ** γ
PREDICTION_LAMBDA_NEIGHBORS = 200          # gol beklentisi (λ) en yakın ~200 maçtan kestirilir
PREDICTION_EMPIRICAL_BLEND = 0.2           # skor olasılığı = %20 komşu frekansı + %80 Poisson(λ)
PREDICTION_MAX_GOALS = 10                  # skor tablosu 0..10 gol
PREDICTION_WEIGHT_PROFILES = {
    "standard": {"1x2": 1.00, "handicap": 0.90, "ou": 0.85, "btts": 0.75, "other": 0.40},
    "1x2":      {"1x2": 1.00, "handicap": 0.70, "ou": 0.55, "btts": 0.45, "other": 0.25},
    "goals":    {"1x2": 0.80, "handicap": 0.70, "ou": 1.00, "btts": 0.95, "other": 0.40},
}
PREDICTION_PROFILE_LABELS = {
    "standard": "Standart",
    "1x2": "1X2 ağırlıklı",
    "goals": "Gol ağırlıklı",
}
PREDICTION_CLASS_LABELS = {
    "1x2": "1X2", "handicap": "Handikap", "ou": "Alt/Üst", "btts": "KG Var/Yok", "other": "Diğer",
}


def _prediction_parse_dt(value):
    from datetime import datetime, timezone

    if value in (None, ""):
        return None
    try:
        parsed = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _prediction_price(value):
    """Ondalık oranı float'a çevirir; geçersiz ya da <= 1 ise None."""
    try:
        number = float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return number if number == number and number > 1.0 else None


def _prediction_family_class(family):
    """Pazar ailesini önem sınıfına ayırır (1X2 / Handikap / Alt-Üst / KG / Diğer)."""
    market = str(family[0]).lower()
    if "handicap" in market or "asian" in market:
        return "handicap"
    if "btts" in market or "both teams" in market or "goal line" in market or "goalline" in market:
        return "btts"
    if "over" in market or "under" in market or "total" in market or "o/u" in market:
        return "ou"
    if market in ("1x2", "match result", "full time result", "fulltime result", "match winner", "moneyline", "winner") \
            or market.startswith(("1x2", "match result", "full time result", "fulltime result", "match winner")):
        return "1x2"
    return "other"


def _prediction_is_half_period(period):
    period = str(period).lower()
    return any(token in period for token in ("half", "1h", "2h", "ht", "1st", "2nd", "first", "second"))


def _prediction_dynamic_tolerance(price):
    """Düşük oranda sıkı (%1.2), yüksek oranda gevşek (%3.5) göreli tolerans."""
    span = PREDICTION_TOLERANCE_ODDS_HIGH - PREDICTION_TOLERANCE_ODDS_LOW
    t = max(0.0, min(1.0, (price - PREDICTION_TOLERANCE_ODDS_LOW) / span))
    return PREDICTION_TOLERANCE_LOW + (PREDICTION_TOLERANCE_HIGH - PREDICTION_TOLERANCE_LOW) * t


def bcss_rank(
    current_markets, exclude_event_id=None, target_date=None, target_league="",
    profile="standard", min_eff_coverage=0.5, half_life_days=None, diagnostics=None,
):
    """Arşivdeki geçmiş maçları BCSS'ye göre (yüksekten düşüğe) sıralar.

    Sadece hedef maçın başlama saatinden ÖNCE oynanmış ve skoru bilinen maçlar aday olur.
    Geçmiş skorlar sıralamada kullanılmaz.
    """
    from math import exp

    weights_by_class = PREDICTION_WEIGHT_PROFILES.get(profile) or PREDICTION_WEIGHT_PROFILES["standard"]
    if half_life_days is None:
        half_life_days = PREDICTION_TIME_HALF_LIFE_DAYS
    cutoff = _prediction_parse_dt(target_date)
    if cutoff is None:  # güvenli taraf: tarih yoksa geçmiş/gelecek ayrımı yapılamaz
        return []
    history, _stats = backend.historical_market_index()

    ref_items, ref_families = [], {}
    for identity, item in (current_markets or {}).items():
        price = _prediction_price(item.get("price"))
        if price is None:
            continue
        family, outcome = _prediction_market_family(identity)
        ref_items.append((identity, family, outcome, price, round(price, 3)))
        ref_families.setdefault(family, {})[outcome] = price
    total = len(ref_items)
    if not total:
        return []

    family_weight = {}
    class_counts = {key: 0 for key in PREDICTION_CLASS_LABELS}
    for family in ref_families:
        klass = _prediction_family_class(family)
        class_counts[klass] += 1
        weight = weights_by_class[klass]
        if _prediction_is_half_period(family[1]):
            weight *= 0.6
        family_weight[family] = weight
    total_weight = sum(family_weight.values()) or 1.0
    target_league = str(target_league or "").strip().lower()
    min_families = min(PREDICTION_MIN_SHARED_FAMILIES, len(ref_families))

    pool, scanned = [], 0
    for entry in history:
        if exclude_event_id is not None and str(entry.get("event_id")) == str(exclude_event_id):
            continue
        candidate_date = _prediction_parse_dt(entry.get("date"))
        if candidate_date is None or candidate_date >= cutoff:
            continue
        if entry.get("home_score") is None or entry.get("away_score") is None:
            continue
        scanned += 1
        old = entry["markets"]
        per_family = {}
        common = exact = within = 0
        relative = []
        for identity, family, _outcome, ref_price, ref_round in ref_items:
            previous = old.get(identity)
            if previous is None:
                continue
            price = _prediction_price(previous.get("price"))
            if price is None:
                continue
            common += 1
            rel = abs(price - ref_price) / ref_price
            relative.append(rel)
            if round(price, 3) == ref_round:
                exact += 1
            if rel <= _prediction_dynamic_tolerance(ref_price):
                within += 1
            bucket = per_family.setdefault(family, ([], []))
            bucket[0].append(ref_price)
            bucket[1].append(price)
        if common < PREDICTION_MIN_COMMON or len(per_family) < min_families:
            continue

        shared_weight = distance_sum = 0.0
        for family, (ref_prices, old_prices) in per_family.items():
            if len(ref_prices) >= 2:
                distance = _prediction_js_distance([1.0 / x for x in ref_prices], [1.0 / x for x in old_prices])
                if distance is None:
                    continue
            else:  # tek ortak seçim: JS tanımsız, göreli farkı kullan
                distance = min(1.0, abs(old_prices[0] / ref_prices[0] - 1.0))
            shared_weight += family_weight[family]
            distance_sum += family_weight[family] * distance
        if shared_weight <= 0:
            continue
        d_js = distance_sum / shared_weight
        family_coverage = shared_weight / total_weight
        selection_coverage = common / total
        c_eff = (family_coverage ** 0.7) * (selection_coverage ** 0.3)
        if c_eff < min_eff_coverage:
            continue
        relative.sort()
        median_rel = (
            relative[common // 2] if common % 2
            else (relative[common // 2 - 1] + relative[common // 2]) / 2
        )
        within_ratio = within / common
        q_tol = ((1.0 - min(median_rel, 0.99)) ** 1.5) * (0.5 + 0.5 * within_ratio)
        days_ago = max(0.0, (cutoff - candidate_date).total_seconds() / 86400.0)
        time_weight = 0.5 ** (days_ago / half_life_days) if half_life_days and half_life_days > 0 else 1.0
        same_league = bool(target_league) and _league_label(entry).strip().lower() == target_league
        pool.append({
            "d_js": d_js, "c_eff": c_eff, "q_tol": q_tol,
            "family_coverage": family_coverage * 100.0,
            "selection_coverage": selection_coverage * 100.0,
            "common": common, "within": within, "exact": exact,
            "median_relative_difference": median_rel,
            "days_ago": days_ago, "time_weight": time_weight,
            "same_league": same_league, "entry": entry, "candidate_date": candidate_date,
        })

    if diagnostics is not None:
        diagnostics.update({
            "scanned": scanned, "qualified": len(pool), "reference_markets": total,
            "reference_families": len(ref_families), "class_counts": class_counts,
        })
    if not pool:
        return []
    distances = sorted(p["d_js"] for p in pool)
    d_scale = max(0.02, distances[len(distances) // 2])  # veriye uyarlanan ölçek: medyan uzaklık
    for p in pool:
        similarity = exp(-p["d_js"] / d_scale)
        bonus = 1.0 + PREDICTION_LEAGUE_BONUS if p["same_league"] else 1.0
        p["bcss"] = min(1.0, similarity * p["c_eff"] * p["q_tol"] * bonus)
    if diagnostics is not None:
        diagnostics["d_scale"] = d_scale
    pool.sort(key=lambda p: (-p["bcss"], -p["c_eff"], -p["exact"], -p["common"], -p["candidate_date"].timestamp()))
    return pool


def bcss_predict_scores(candidates, k=50):
    """BCSS sıralı adaylardan skor olasılıklarını (Poisson yumuşatmalı) hesaplar."""
    from math import exp, factorial

    usable = []
    for candidate in candidates[:max(k, PREDICTION_LAMBDA_NEIGHBORS)]:
        try:
            home = int(float(candidate["entry"].get("home_score")))
            away = int(float(candidate["entry"].get("away_score")))
        except (TypeError, ValueError):
            continue
        weight = (candidate["bcss"] ** PREDICTION_SHARPNESS) * candidate["time_weight"]
        usable.append((min(home, PREDICTION_MAX_GOALS), min(away, PREDICTION_MAX_GOALS), candidate, weight))
    if not usable:
        return None

    lambda_rows = usable[:PREDICTION_LAMBDA_NEIGHBORS]
    lambda_weight = sum(row[3] for row in lambda_rows)
    if lambda_weight <= 0:
        return None
    lam_home = sum(row[3] * row[0] for row in lambda_rows) / lambda_weight
    lam_away = sum(row[3] * row[1] for row in lambda_rows) / lambda_weight

    sample = usable[:k]
    sample_weight = sum(row[3] for row in sample)
    sample_weight2 = sum(row[3] ** 2 for row in sample)
    empirical, groups = {}, {}
    for home, away, candidate, weight in sample:
        empirical[(home, away)] = empirical.get((home, away), 0.0) + weight / sample_weight
        group = groups.setdefault((home, away), {"count": 0, "bcss": []})
        group["count"] += 1
        group["bcss"].append(candidate["bcss"])

    def _pmf(lam):
        lam = max(lam, 0.05)
        return [exp(-lam) * lam ** n / factorial(n) for n in range(PREDICTION_MAX_GOALS + 1)]

    pmf_home, pmf_away = _pmf(lam_home), _pmf(lam_away)
    blend = PREDICTION_EMPIRICAL_BLEND
    probs = {}
    for h in range(PREDICTION_MAX_GOALS + 1):
        for a in range(PREDICTION_MAX_GOALS + 1):
            probs[(h, a)] = blend * empirical.get((h, a), 0.0) + (1.0 - blend) * pmf_home[h] * pmf_away[a]
    norm = sum(probs.values()) or 1.0
    probs = {key: value / norm for key, value in probs.items()}

    mean_bcss = sum(row[2]["bcss"] for row in sample) / len(sample)
    effective_n = (sample_weight ** 2 / sample_weight2) if sample_weight2 else 0.0
    ranked = sorted(probs.items(), key=lambda item: item[1], reverse=True)
    rows = []
    for (h, a), p in ranked[:8]:
        group = groups.get((h, a))
        rows.append({
            "home": h, "away": a, "prob": p * 100.0,
            "count": group["count"] if group else 0,
            "empirical": empirical.get((h, a), 0.0) * 100.0,
            "poisson": pmf_home[h] * pmf_away[a] * 100.0,
            "mean_bcss": (sum(group["bcss"]) / len(group["bcss"])) if group else None,
        })
    low_sample = len(sample) < PREDICTION_MIN_SAMPLE
    if low_sample:
        reliability = "Düşük (örneklem < %d)" % PREDICTION_MIN_SAMPLE
    elif mean_bcss >= 0.50 and effective_n >= 20:
        reliability = "Yüksek"
    elif mean_bcss >= 0.30 and effective_n >= 12:
        reliability = "Orta"
    else:
        reliability = "Düşük"
    home_win = sum(p for (h, a), p in probs.items() if h > a) * 100.0
    draw = sum(p for (h, a), p in probs.items() if h == a) * 100.0
    away_win = sum(p for (h, a), p in probs.items() if h < a) * 100.0
    over_25 = sum(p for (h, a), p in probs.items() if h + a >= 3) * 100.0
    btts = sum(p for (h, a), p in probs.items() if h > 0 and a > 0) * 100.0
    return {
        "rows": rows, "probs": probs, "n": len(sample), "k": k,
        "lambda_home": lam_home, "lambda_away": lam_away,
        "mean_bcss": mean_bcss, "effective_n": effective_n,
        "low_sample": low_sample, "reliability": reliability,
        "home_win": home_win, "draw": draw, "away_win": away_win,
        "over_25": over_25, "btts": btts,
    }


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
        st.markdown("##### Tahmin skor · BCSS modeli")
        if current_markets:
            _ctl1, _ctl2, _ctl3, _ctl4 = st.columns(4)
            _profile = _ctl1.selectbox(
                "Pazar ağırlık profili",
                list(PREDICTION_PROFILE_LABELS),
                format_func=lambda key: PREDICTION_PROFILE_LABELS[key],
                key="bcss_profile",
            )
            _min_eff = _ctl2.slider(
                "Minimum etkin kapsama", 0.10, 0.95, 0.50, 0.05, key="bcss_min_eff",
                help="Aday maçın, bu maçın pazar ailelerini ve seçimlerini ne kadar kapsadığı (0–1).",
            )
            _sample_k = _ctl3.selectbox(
                "Örneklem büyüklüğü (en yakın K maç)", [20, 50, 100], index=1, key="bcss_sample_k",
            )
            _window_days = _ctl4.selectbox(
                "Zaman penceresi", [0, 1, 2, 3, 7, 14],
                format_func=lambda days: "Tüm arşiv (zaman çürümeli)" if days == 0 else f"Son {days} gün",
                key="bcss_window_days",
            )
            st.caption(
                "BCSS = benzerlik (aile-ağırlıklı Jensen–Shannon) × etkin kapsama × tolerans kalitesi. "
                "Geçmiş skorlar sıralamaya girmez; yalnızca benzer maçın gerçekleşmiş sonucudur ve yalnızca "
                "bu maçın başlama saatinden önce oynanmış maçlar aday olur."
            )
            _market_fingerprint = tuple(sorted(
                (str(identity), str(_odds_decimal(item.get("price"))))
                for identity, item in current_markets.items()
            ))
            _predict_key = (
                str(selected_fixture.get("id")), _market_fingerprint, str(selected_fixture.get("date") or ""),
                _profile, _min_eff, PREDICTION_TIME_HALF_LIFE_DAYS, "bcss-v1",
            )
            if st.session_state.get("bcss_cache_key") != _predict_key:
                _bcss_diag = {}
                with st.spinner("BCSS: arşivdeki tüm maçlar karşılaştırılıyor..."):
                    st.session_state["bcss_cache"] = bcss_rank(
                        current_markets,
                        exclude_event_id=selected_fixture.get("id"),
                        target_date=selected_fixture.get("date"),
                        target_league=_league_label(selected_fixture),
                        profile=_profile,
                        min_eff_coverage=_min_eff,
                        diagnostics=_bcss_diag,
                    )
                st.session_state["bcss_diag"] = _bcss_diag
                st.session_state["bcss_cache_key"] = _predict_key
            _bcss_all = st.session_state.get("bcss_cache") or []
            _bcss_diag = st.session_state.get("bcss_diag") or {}
            _bcss_pool = [c for c in _bcss_all if _window_days == 0 or c["days_ago"] <= _window_days]
            _bcss_pred = bcss_predict_scores(_bcss_pool, _sample_k) if _bcss_pool else None

            def _goal_text(value):
                try:
                    return str(int(float(value)))
                except (TypeError, ValueError):
                    return "?"

            if _prediction_parse_dt(selected_fixture.get("date")) is None:
                st.warning("Seçilen maçın tarihi okunamadığı için maç öncesi karşılaştırma yapılamadı.")
            elif not _bcss_pred:
                st.info(
                    "Bu ayarlarla yeterli ortak pazarı olan, skoru bilinen geçmiş maç bulunamadı. "
                    "Minimum etkin kapsamayı düşürmeyi veya zaman penceresini genişletmeyi dene."
                )
                if _bcss_diag:
                    st.caption(
                        f"Taranan maç: {_bcss_diag.get('scanned', 0):,} · kapsama şartını geçen: {_bcss_diag.get('qualified', 0):,}"
                    )
            else:
                _top_cols = st.columns(4)
                for _idx, _row in enumerate(_bcss_pred["rows"][:3], start=1):
                    _top_cols[_idx - 1].metric(
                        f"Tahmin skor {_idx}" + (" (en olası)" if _idx == 1 else ""),
                        f"{_row['home']}–{_row['away']}",
                        f"%{_row['prob']:.1f} · {_row['count']}/{_bcss_pred['n']}",
                        delta_color="off",
                    )
                _top_cols[3].metric(
                    "Güven", _bcss_pred["reliability"],
                    f"ort. BCSS {_bcss_pred['mean_bcss']:.2f}", delta_color="off",
                )
                if _bcss_pred["low_sample"]:
                    st.warning(
                        f"Örneklem küçük ({_bcss_pred['n']} maç < {PREDICTION_MIN_SAMPLE}); skor tahmini düşük güvenlidir. "
                        "Zaman penceresini genişletmeyi veya minimum etkin kapsamayı düşürmeyi dene."
                    )
                _res_cols = st.columns(5)
                _res_cols[0].metric("Ev galibiyeti (1)", f"%{_bcss_pred['home_win']:.1f}")
                _res_cols[1].metric("Beraberlik (X)", f"%{_bcss_pred['draw']:.1f}")
                _res_cols[2].metric("Deplasman (2)", f"%{_bcss_pred['away_win']:.1f}")
                _res_cols[3].metric("2.5 Üst", f"%{_bcss_pred['over_25']:.1f}")
                _res_cols[4].metric("KG Var", f"%{_bcss_pred['btts']:.1f}")
                st.caption(
                    f"Beklenen gol (ev–dep): {_bcss_pred['lambda_home']:.2f} – {_bcss_pred['lambda_away']:.2f}. "
                    "Yüzdeler modelin tahminidir; kalibre edilmiş bahis olasılığı değildir. "
                    "Tek bir skorun olasılığı futbolda doğası gereği düşüktür (genelde %8–15)."
                )

                st.markdown("**BCSS sıralamasında en benzer 5 maç**")
                st.dataframe(
                    [
                        {
                            "Sıra": _rank,
                            "Geçmiş karşılaşma": f"{_c['entry'].get('home_team') or '—'} – {_c['entry'].get('away_team') or '—'}",
                            "MS skoru": f"{_goal_text(_c['entry'].get('home_score'))}–{_goal_text(_c['entry'].get('away_score'))}",
                            "BCSS": f"{_c['bcss']:.3f}",
                            "JS uzaklığı": f"{_c['d_js']:.4f}",
                            "Etkin kapsama": f"{_c['c_eff']:.2f}",
                            "Tolerans kalitesi": f"{_c['q_tol']:.2f}",
                            "Aile kapsama %": f"{_c['family_coverage']:.0f}%",
                            "Dinamik tolerans içi": f"{_c['within']}/{_c['common']}",
                            "Tam oran": _c["exact"] if _c["exact"] else "",
                            "Tarih": _c["entry"].get("date") or "—",
                            "Lig": _league_label(_c["entry"]) or "—",
                        }
                        for _rank, _c in enumerate(_bcss_pool[:5], start=1)
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

                st.markdown(f"**Skor olasılıkları · en yakın {_bcss_pred['n']} maç (en olası 8)**")
                st.dataframe(
                    [
                        {
                            "Skor": f"{_r['home']}–{_r['away']}",
                            "Model olasılığı": f"{_r['prob']:.1f}%",
                            "Örneklemde": f"{_r['count']}/{_bcss_pred['n']}",
                            "Ağırlıklı pay": f"{_r['empirical']:.1f}%",
                            "Poisson payı": f"{_r['poisson']:.1f}%",
                            "Ort. BCSS": f"{_r['mean_bcss']:.2f}" if _r["mean_bcss"] is not None else "—",
                        }
                        for _r in _bcss_pred["rows"]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
                _class_text = ", ".join(
                    f"{PREDICTION_CLASS_LABELS[key]} {count}"
                    for key, count in (_bcss_diag.get("class_counts") or {}).items() if count
                )
                st.caption(
                    "Skor olasılığı = %20 benzer maçların ağırlıklı skor frekansı + %80 Poisson(λ). λ, en yakın "
                    f"~{PREDICTION_LAMBDA_NEIGHBORS} maçın BCSS^{PREDICTION_SHARPNESS:.0f} × zaman çürümesi (yarı ömür "
                    f"{PREDICTION_TIME_HALF_LIFE_DAYS:.0f} gün) ağırlıklı gol ortalamasıdır. Tolerans dinamiktir: "
                    f"%{PREDICTION_TOLERANCE_LOW * 100:.1f} (oran ≤ {PREDICTION_TOLERANCE_ODDS_LOW:.2f}) – "
                    f"%{PREDICTION_TOLERANCE_HIGH * 100:.1f} (oran ≥ {PREDICTION_TOLERANCE_ODDS_HIGH:.2f}). "
                    "Aynı lig BCSS'ye +%5 bonus verir. Tam oran = 3 ondalıkta birebir aynı oran (yoksa boş)."
                )
                st.caption(
                    f"Tanı: bu maçın {_bcss_diag.get('reference_markets', 0)} pazar seçimi, "
                    f"{_bcss_diag.get('reference_families', 0)} pazar ailesi ({_class_text}) · "
                    f"taranan maç {_bcss_diag.get('scanned', 0):,} · şartları geçen {_bcss_diag.get('qualified', 0):,} · "
                    f"etkin örnek {_bcss_pred['effective_n']:.0f} · uzaklık ölçeği {_bcss_diag.get('d_scale', 0):.3f}. "
                    "'Diğer' sayısı çok yüksekse pazar adları sınıflandırılamamış olabilir."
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
