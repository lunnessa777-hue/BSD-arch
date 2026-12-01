#!/usr/bin/env python3
"""BSD Analytics: private Historical Match Finder web application."""
from __future__ import annotations
import gzip, hashlib, hmac, json, os, re, secrets, unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
import requests
from flask import Flask, jsonify, redirect, render_template, request, session, url_for

BASE_URL = "https://sports.bzzoiro.com/api/v2/"
DATA_ROOT = Path(os.environ.get("BSD_ARCHIVE_DIR", "data/football"))
TOKEN = os.environ.get("BSD_API_KEY", "").strip()
APP_PASSWORD = os.environ.get("BSD_APP_PASSWORD", "")
SESSION_SECRET = os.environ.get("BSD_SESSION_SECRET", "")
PAGE_SIZE = 200
app = Flask(__name__)
app.secret_key = SESSION_SECRET or None
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.environ.get("BSD_COOKIE_SECURE", "0").lower() in ("1", "true", "yes"), PERMANENT_SESSION_LIFETIME=timedelta(hours=8))

@app.before_request
def require_login():
    if request.endpoint in ("login", "static"):
        return None
    if not APP_PASSWORD or not SESSION_SECRET:
        if request.path.startswith("/api/"):
            return jsonify({"error": "BSD_APP_PASSWORD ve BSD_SESSION_SECRET sunucu ortamında tanımlanmalı."}), 503
        return render_template("login.html", setup_error=True, csrf_token=""), 503
    if not session.get("authenticated"):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Oturum gerekli. Önce giriş yapın."}), 401
        return redirect(url_for("login"))
    return None

@app.route("/login", methods=["GET", "POST"])
def login():
    if not APP_PASSWORD or not SESSION_SECRET:
        return render_template("login.html", setup_error=True, csrf_token=""), 503
    if session.get("authenticated") and request.method == "GET":
        return redirect(url_for("home"))
    if request.method == "POST":
        supplied_csrf = request.form.get("csrf_token", "")
        expected_csrf = session.get("login_csrf", "")
        if not expected_csrf or not hmac.compare_digest(supplied_csrf, expected_csrf):
            session["login_csrf"] = secrets.token_urlsafe(32)
            return render_template("login.html", error="Oturum doğrulaması başarısız. Sayfayı yenileyip tekrar deneyin.", csrf_token=session["login_csrf"]), 400
        supplied_password = request.form.get("password", "")
        if hmac.compare_digest(supplied_password.encode("utf-8"), APP_PASSWORD.encode("utf-8")):
            session.clear()
            session["authenticated"] = True
            session.permanent = True
            return redirect(url_for("home"))
        session["login_csrf"] = secrets.token_urlsafe(32)
        return render_template("login.html", error="Şifre hatalı. Tekrar deneyin.", csrf_token=session["login_csrf"]), 401
    token = secrets.token_urlsafe(32)
    session["login_csrf"] = token
    return render_template("login.html", error=None, setup_error=False, csrf_token=token)

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

class BSDAPIError(RuntimeError):
    pass

def api_get(path: str, params: dict[str, Any] | None = None) -> Any:
    # The user-facing archive application is deliberately offline from BSD.
    # Only scripts/archive_football.py is allowed to collect fresh API data.
    raise BSDAPIError("BSD API erişimi uygulamada tamamen kapalı. GitHub arşivindeki kayıtlı veriler kullanılmalı.")
    try:
        response = requests.get(BASE_URL + path.lstrip("/"), headers={"Authorization": f"Token {TOKEN}", "Accept": "application/json"}, params=params or {}, timeout=25)
    except requests.RequestException as exc:
        raise BSDAPIError(f"BSD API bağlantı hatası: {exc}") from exc
    if response.status_code >= 400:
        try: detail = response.json()
        except ValueError: detail = response.text[:300]
        raise BSDAPIError(f"BSD API HTTP {response.status_code}: {detail}")
    try: return response.json()
    except ValueError as exc: raise BSDAPIError("BSD API geçerli JSON döndürmedi.") from exc

def rows_from(payload: Any) -> list[dict]:
    if isinstance(payload, list): return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in ("results", "data", "events", "odds"):
            value = payload.get(key)
            if isinstance(value, list): return [x for x in value if isinstance(x, dict)]
    return []

def paginated(path: str, params: dict[str, Any]) -> list[dict]:
    all_rows, offset = [], 0
    while True:
        batch = rows_from(api_get(path, {**params, "limit": PAGE_SIZE, "offset": offset}))
        all_rows.extend(batch)
        if len(batch) < PAGE_SIZE: break
        offset += len(batch)
    return all_rows

def get_value(obj: dict, *keys: str):
    for key in keys:
        value = obj.get(key)
        if value is not None: return value
    return None

def score_pair(event: dict, period: str) -> tuple[Any, Any]:
    """Read a score pair without treating missing scores as 0-0."""
    if period == "ht":
        home_keys = ("half_time_home_score", "halftime_home_score", "home_half_time_score", "home_halftime_score", "half_time_home_goals", "ht_home_score", "home_ht_score", "ht_home", "home_score_ht", "home_half_time")
        away_keys = ("half_time_away_score", "halftime_away_score", "away_half_time_score", "away_halftime_score", "half_time_away_goals", "ht_away_score", "away_ht_score", "ht_away", "away_score_ht", "away_half_time")
        nested_keys = ("half_time", "halftime", "ht", "halfTime", "half_time_score", "halftime_score")
        pair_keys = ("half_time_score", "halftime_score", "ht_score")
    else:
        home_keys = ("home_score", "home_goals", "full_time_home_score", "fulltime_home_score", "ft_home_score")
        away_keys = ("away_score", "away_goals", "full_time_away_score", "fulltime_away_score", "ft_away_score")
        nested_keys = ("full_time", "fulltime", "ft", "fullTime", "full_time_score", "fulltime_score")
        pair_keys = ("full_time_score", "fulltime_score", "ft_score")

    home, away = get_value(event, *home_keys), get_value(event, *away_keys)
    if home is not None and away is not None:
        return home, away

    containers = [event]
    containers.extend(
        value for key in ("score", "scores", "result", "results", "half_time", "halftime", "ht")
        if isinstance((value := event.get(key)), dict)
    )
    for container in containers:
        for key in (*nested_keys, *pair_keys):
            pair = container.get(key)
            if isinstance(pair, dict):
                h = get_value(pair, "home", "home_score", "home_goals", "h")
                a = get_value(pair, "away", "away_score", "away_goals", "a")
                if h is not None and a is not None:
                    return h, a
            if isinstance(pair, str):
                import re
                found = re.fullmatch(r"\s*(\d+)\s*[-:]\s*(\d+)\s*", pair)
                if found:
                    return int(found.group(1)), int(found.group(2))
    return home, away

def norm_name(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold().strip())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "", value)

def event_sides(event: dict) -> tuple[str, str]:
    home, away = get_value(event, "home_team", "home", "home_name"), get_value(event, "away_team", "away", "away_name")
    if isinstance(home, dict): home = get_value(home, "name", "short_name")
    if isinstance(away, dict): away = get_value(away, "name", "short_name")
    return str(home or ""), str(away or "")

def find_fixtures(home_name: str, away_name: str) -> list[dict]:
    home_rows = paginated("events/", {"team_name": home_name, "status": "upcoming"})
    away_rows = paginated("events/", {"team_name": away_name, "status": "upcoming"})
    away_ids = {str(get_value(e, "id", "event_id")) for e in away_rows}
    wanted_home, wanted_away, matches, seen = norm_name(home_name), norm_name(away_name), [], set()
    for event in home_rows:
        event_id = get_value(event, "id", "event_id")
        if event_id is None or str(event_id) not in away_ids or str(event_id) in seen: continue
        detail = api_get(f"events/{event_id}/")
        if isinstance(detail, dict) and isinstance(detail.get("event"), dict):
            detail = detail["event"]
        if not isinstance(detail, dict): detail = event
        home, away = event_sides(detail)
        if norm_name(home) != wanted_home or norm_name(away) != wanted_away: continue
        seen.add(str(event_id))
        matches.append({"id": event_id, "home_team": home, "away_team": away, "date": get_value(detail, "event_date", "date", "kickoff_at"), "league": get_value(detail, "league_name", "league"), "status": get_value(detail, "status")})
    return sorted(matches, key=lambda x: str(x.get("date") or ""))

def get_consensus_1x2(event_id: int | str) -> dict:
    payload = api_get(f"events/{event_id}/odds/")
    odds = payload.get("odds", {}) if isinstance(payload, dict) else {}
    return {"home": odds.get("home_win"), "draw": odds.get("draw"), "away": odds.get("away_win")}

def price_key(value: Any) -> str | None:
    if value is None: return None
    try: number = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError): return None
    return format(number, ".2f") if number > 1 else None

def read_gzip_json(path: Path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle: return json.load(handle)
    except (OSError, EOFError, json.JSONDecodeError): return None

# --- League name resolution -------------------------------------------------
# Events may carry the league as a plain name, as a nested object, or only as an
# ID that has to be resolved through the archived /leagues/ catalogue. The
# catalogue file can live in several places, so all of them are searched.

LEAGUE_NAME_KEYS = ("league_name", "competition_name", "tournament_name", "league", "competition", "tournament", "unique_tournament")
LEAGUE_ID_KEYS = ("league_id", "competition_id", "tournament_id", "leagueId")


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"none", "null", "nan", "-", "—"}:
        return None
    return text


def _leagues_catalogue_paths() -> list[Path]:
    candidates: list[Path] = []
    for base in (DATA_ROOT, DATA_ROOT / "upcoming", DATA_ROOT.parent):
        candidates.append(base / "leagues.json.gz")
    if DATA_ROOT.exists():
        candidates.extend(sorted(DATA_ROOT.glob("*/leagues.json.gz")))
        candidates.extend(sorted(DATA_ROOT.rglob("leagues.json.gz")))
    unique, seen = [], set()
    for path in candidates:
        key = str(path)
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


def _fill_league_lookup(payload: Any, lookup: dict[str, str]) -> None:
    if isinstance(payload, dict):
        inner = payload.get("results") or payload.get("data") or payload.get("leagues")
        if isinstance(inner, (list, dict)):
            payload = inner
    if isinstance(payload, list):
        for league in payload:
            if not isinstance(league, dict):
                continue
            league_id = get_value(league, "id", "league_id")
            name = _clean_text(get_value(league, "name", "league_name", "short_name"))
            if league_id is not None and name:
                lookup[str(league_id)] = name
    elif isinstance(payload, dict):
        # Mapping style catalogue: {"12": "Süper Lig", "13": {"name": "..."}}
        for key, value in payload.items():
            if not str(key).isdigit():
                continue
            if isinstance(value, dict):
                value = get_value(value, "name", "league_name", "short_name")
            name = _clean_text(value)
            if name:
                lookup[str(key)] = name


@lru_cache(maxsize=1)
def archived_league_lookup() -> dict[str, str]:
    """Resolve BSD league IDs using the archived /leagues/ catalogue."""
    lookup: dict[str, str] = {}
    for path in _leagues_catalogue_paths():
        if not path.exists():
            continue
        _fill_league_lookup(read_gzip_json(path), lookup)
    return lookup


def event_league_name(event: dict) -> str | None:
    """Read inline league metadata first, then resolve league IDs from the catalogue."""
    if not isinstance(event, dict):
        return None
    ids: list[str] = []
    for key in LEAGUE_NAME_KEYS:
        value = event.get(key)
        if isinstance(value, dict):
            for name_key in ("name", "league_name", "short_name", "title"):
                text = _clean_text(value.get(name_key))
                if text and not text.isdigit():
                    return text
            nested = value.get("unique_tournament") or value.get("league") or value.get("competition")
            if isinstance(nested, dict):
                text = _clean_text(get_value(nested, "name", "league_name", "short_name", "title"))
                if text and not text.isdigit():
                    return text
            for id_key in ("id", "league_id"):
                text = _clean_text(value.get(id_key))
                if text:
                    ids.append(text)
            continue
        text = _clean_text(value)
        if text:
            if text.isdigit():
                ids.append(text)
            else:
                return text
    for key in LEAGUE_ID_KEYS:
        text = _clean_text(event.get(key))
        if text:
            ids.append(text)
    lookup = archived_league_lookup()
    for league_id in ids:
        name = lookup.get(league_id)
        if name:
            return name
    return None


def league_diagnostics(sample_limit: int = 5000) -> dict:
    """Report how many archived events resolve to a league name, and why not."""
    lookup = archived_league_lookup()
    report: dict[str, Any] = {
        "data_root": str(DATA_ROOT),
        "data_root_exists": DATA_ROOT.exists(),
        "catalogue_files_found": [str(p) for p in _leagues_catalogue_paths() if p.exists()],
        "catalogue_size": len(lookup),
        "events_checked": 0,
        "with_league_name": 0,
        "without_league_name": 0,
        "first_event_keys": [],
        "unresolved_examples": [],
    }
    if not DATA_ROOT.exists():
        return report
    for event_file in sorted(DATA_ROOT.rglob("events.json.gz")):
        events = read_gzip_json(event_file)
        if not isinstance(events, list):
            continue
        for event in events:
            if not isinstance(event, dict):
                continue
            if report["events_checked"] >= sample_limit:
                return report
            if not report["first_event_keys"]:
                report["first_event_keys"] = sorted(event.keys())
            report["events_checked"] += 1
            if event_league_name(event):
                report["with_league_name"] += 1
            else:
                report["without_league_name"] += 1
                if len(report["unresolved_examples"]) < 5:
                    report["unresolved_examples"].append({
                        key: value for key, value in event.items()
                        if any(token in key.lower() for token in ("league", "compet", "tourn", "season", "country"))
                    })
    return report

@lru_cache(maxsize=1)
def historical_index() -> tuple[dict, dict]:
    index, stats, seen_ids = {}, {"event_files": 0, "events_seen": 0, "odds_files": 0, "indexed": 0, "missing_opening": 0}, set()
    if not DATA_ROOT.exists(): return index, stats
    for event_file in sorted(DATA_ROOT.rglob("events.json.gz")):
        events = read_gzip_json(event_file)
        if not isinstance(events, list): continue
        stats["event_files"] += 1
        odds_dir = event_file.parent / "odds"
        for event in events:
            if not isinstance(event, dict): continue
            event_id = get_value(event, "id", "event_id")
            if event_id is None or str(event_id) in seen_ids: continue
            seen_ids.add(str(event_id)); stats["events_seen"] += 1
            rows = read_gzip_json(odds_dir / f"{event_id}.json.gz")
            if not isinstance(rows, list): continue
            stats["odds_files"] += 1
            prices = {}
            for row in rows:
                if not isinstance(row, dict) or row.get("market") != "1x2": continue
                if row.get("bookmaker_slug") not in (None, "consensus"): continue
                outcome = str(row.get("outcome", "")).upper()
                if outcome not in ("HOME", "DRAW", "AWAY"): continue
                key = price_key(row.get("opening_decimal_odds"))
                if key is None:
                    stats["missing_opening"] += 1
                    continue
                prices[outcome] = key
            if all(k in prices for k in ("HOME", "DRAW", "AWAY")):
                combo = (prices["HOME"], prices["DRAW"], prices["AWAY"])
                home, away = event_sides(event)
                index.setdefault(combo, []).append({"event_id": event_id, "date": get_value(event, "event_date", "date", "kickoff_at"), "league": event_league_name(event), "home_team": home, "away_team": away, "home_score": get_value(event, "home_score"), "away_score": get_value(event, "away_score"), "status": get_value(event, "status"), "odds": {"home": float(combo[0]), "draw": float(combo[1]), "away": float(combo[2])}})
                stats["indexed"] += 1
    for matches in index.values(): matches.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    return index, stats


def pre_match_expected_goals(home_team: str, away_team: str, fixture_date: Any, last_n: int = 5) -> dict:
    """Estimate goal rates from each team's latest prior matches, regardless of venue."""
    from datetime import datetime

    def _parse_dt(value):
        if value is None:
            return None
        text = str(value).strip().replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            return None

    cutoff = _parse_dt(fixture_date)
    empty = {"home_lambda": None, "away_lambda": None, "home_sample": 0, "away_sample": 0,
             "home_matches": [], "away_matches": []}
    if cutoff is None or not home_team or not away_team or not DATA_ROOT.exists():
        return empty

    home_key, away_key = norm_name(home_team), norm_name(away_team)
    # Merge repeated event snapshots instead of accepting the first copy encountered.
    events_by_id: dict[str, dict] = {}
    for event_file in sorted(DATA_ROOT.rglob("events.json.gz")):
        events = read_gzip_json(event_file)
        if not isinstance(events, list):
            continue
        for event in events:
            if not isinstance(event, dict):
                continue
            event_id = get_value(event, "id", "event_id")
            if event_id is None:
                continue
            key = str(event_id)
            previous = events_by_id.get(key, {})
            events_by_id[key] = {
                **previous,
                **{field: value for field, value in event.items() if value is not None},
            }

    finished_statuses = {
        "finished", "complete", "completed", "ended", "ft", "full_time",
        "after_extra_time", "after_penalties", "finished_after_extra_time",
        "finished_after_penalties",
    }
    prior_home, prior_away = [], []
    for event_id, event in events_by_id.items():
        event_date = get_value(event, "event_date", "date", "kickoff_at")
        match_dt = _parse_dt(event_date)
        if match_dt is None:
            continue
        # A date-only fixture cutoff means midnight: same-day matches are excluded.
        if cutoff.tzinfo is None and match_dt.tzinfo is not None:
            cutoff_cmp, match_cmp = cutoff.replace(tzinfo=match_dt.tzinfo), match_dt
        elif cutoff.tzinfo is not None and match_dt.tzinfo is None:
            cutoff_cmp, match_cmp = cutoff, match_dt.replace(tzinfo=cutoff.tzinfo)
        else:
            cutoff_cmp, match_cmp = cutoff, match_dt
        if match_cmp >= cutoff_cmp:
            continue
        status = str(get_value(event, "status", "event_status") or "").strip().lower()
        if status not in finished_statuses:
            continue
        scored_home, scored_away = score_pair(event, "ft")
        try:
            scored_home, scored_away = int(scored_home), int(scored_away)
        except (TypeError, ValueError):
            continue
        match_home, match_away = event_sides(event)
        common = {
            "event_id": event_id, "date": event_date,
            "home_team": match_home, "away_team": match_away,
            "home_score": scored_home, "away_score": scored_away,
            "_sort": match_cmp,
        }
        # Each selected team's sample is its own latest matches, home or away.
        if norm_name(match_home) == home_key:
            prior_home.append({
                **common, "venue": "İç saha",
                "team_goals": scored_home, "opponent_goals": scored_away,
            })
        elif norm_name(match_away) == home_key:
            prior_home.append({
                **common, "venue": "Deplasman",
                "team_goals": scored_away, "opponent_goals": scored_home,
            })
        if norm_name(match_home) == away_key:
            prior_away.append({
                **common, "venue": "İç saha",
                "team_goals": scored_home, "opponent_goals": scored_away,
            })
        elif norm_name(match_away) == away_key:
            prior_away.append({
                **common, "venue": "Deplasman",
                "team_goals": scored_away, "opponent_goals": scored_home,
            })

    prior_home.sort(key=lambda row: row["_sort"], reverse=True)
    prior_away.sort(key=lambda row: row["_sort"], reverse=True)
    sample_size = max(1, int(last_n))
    home_matches, away_matches = prior_home[:sample_size], prior_away[:sample_size]
    public = lambda rows: [{k: v for k, v in row.items() if k != "_sort"} for row in rows]
    if not home_matches or not away_matches:
        return {
            **empty,
            "home_sample": len(home_matches), "away_sample": len(away_matches),
            "home_matches": public(home_matches), "away_matches": public(away_matches),
        }

    home_scored_avg = sum(row["team_goals"] for row in home_matches) / len(home_matches)
    home_conceded_avg = sum(row["opponent_goals"] for row in home_matches) / len(home_matches)
    away_scored_avg = sum(row["team_goals"] for row in away_matches) / len(away_matches)
    away_conceded_avg = sum(row["opponent_goals"] for row in away_matches) / len(away_matches)
    return {
        "home_lambda": (home_scored_avg + away_conceded_avg) / 2,
        "away_lambda": (away_scored_avg + home_conceded_avg) / 2,
        "home_sample": len(home_matches), "away_sample": len(away_matches),
        "home_scored_avg": home_scored_avg, "home_conceded_avg": home_conceded_avg,
        "away_scored_avg": away_scored_avg, "away_conceded_avg": away_conceded_avg,
        "home_matches": public(home_matches), "away_matches": public(away_matches),
    }


@app.get("/")
def home(): return render_template("index.html")

@app.get("/api/fixtures")
def fixtures():
    home_name, away_name = request.args.get("home", "").strip(), request.args.get("away", "").strip()
    if len(home_name) < 2 or len(away_name) < 2: return jsonify({"error": "Ev sahibi ve deplasman takım adlarını girin."}), 400
    return jsonify({"fixtures": find_archived_fixtures(home_name, away_name)})

@app.get("/api/fixture/<int:event_id>/odds")
def fixture_odds(event_id: int):
    return jsonify({"event_id": event_id, "odds": get_archived_consensus_1x2(event_id)})

@app.get("/api/historical-matches")
def historical_matches():
    values = [price_key(request.args.get(k)) for k in ("home", "draw", "away")]
    if any(v is None for v in values): return jsonify({"error": "Üç geçerli 1X2 oranı gerekli."}), 400
    index, stats = historical_index()
    matches = index.get(tuple(values), [])
    return jsonify({"matches": matches, "count": len(matches), "odds": {"home": float(values[0]), "draw": float(values[1]), "away": float(values[2])}, "index_stats": stats, "matching": "exact", "historical_price_basis": "opening consensus 1X2"})

@app.post("/api/rebuild-index")
def rebuild_index():
    clear_archive_caches()
    _, stats = historical_index()
    return jsonify({"status": "rebuilt", "index_stats": stats})

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "archive_dir_exists": DATA_ROOT.exists(), "api_key_configured": False, "archive_only": True})

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8000")), debug=False)


# Robust fixture lookup: BSD's team_name filter is fuzzy, so the two result
# sets must be unioned rather than intersected. The detail endpoint is the
# authority for home/away orientation.
def find_fixtures(home_name: str, away_name: str) -> list[dict]:
    wanted_home, wanted_away = norm_name(home_name), norm_name(away_name)
    if not wanted_home or not wanted_away:
        return []
    by_id: dict[str, dict] = {}
    for team_query in (home_name, away_name):
        rows = paginated("events/", {"team_name": team_query, "status": "upcoming"})
        for event in rows:
            event_id = get_value(event, "id", "event_id")
            if event_id is not None:
                by_id.setdefault(str(event_id), event)

    matches = []
    for event_id, summary in by_id.items():
        try:
            detail = api_get(f"events/{event_id}/")
        except BSDAPIError:
            # A stale list row should not prevent other fixtures from being found.
            detail = summary
        if isinstance(detail, dict) and isinstance(detail.get("event"), dict):
            detail = detail["event"]
        if not isinstance(detail, dict):
            detail = summary
        home, away = event_sides(detail)
        if not home or not away:
            home, away = event_sides(summary)
        if norm_name(home) != wanted_home or norm_name(away) != wanted_away:
            continue
        matches.append({
            "id": get_value(detail, "id", "event_id") or get_value(summary, "id", "event_id"),
            "home_team": home,
            "away_team": away,
            "date": get_value(detail, "event_date", "date", "kickoff_at") or get_value(summary, "event_date", "date", "kickoff_at"),
            "league": get_value(detail, "league_name", "league") or get_value(summary, "league_name", "league"),
            "status": get_value(detail, "status") or get_value(summary, "status"),
        })
    return sorted(matches, key=lambda x: str(x.get("date") or ""))


@lru_cache(maxsize=1)
def archived_team_names() -> tuple[str, ...]:
    names = set()
    if not DATA_ROOT.exists():
        return ()
    for event_file in DATA_ROOT.rglob("events.json.gz"):
        events = read_gzip_json(event_file)
        if not isinstance(events, list):
            continue
        for event in events:
            if isinstance(event, dict):
                home, away = event_sides(event)
                if home:
                    names.add(home)
                if away:
                    names.add(away)
    upcoming = read_gzip_json(DATA_ROOT / "upcoming" / "events.json.gz")
    if isinstance(upcoming, list):
        for event in upcoming:
            if isinstance(event, dict):
                home, away = event_sides(event)
                if home:
                    names.add(home)
                if away:
                    names.add(away)
    return tuple(sorted(names, key=str.casefold))


# Normalise Turkish dotless-i as well as accents/punctuation for team matching.
def norm_name(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value).casefold().strip())
    value = value.replace("ı", "i")
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "", value)


def event_sides(event: dict) -> tuple[str, str]:
    teams = event.get("teams") if isinstance(event.get("teams"), dict) else {}
    home = get_value(event, "home_team", "home_team_name", "home", "home_name")
    away = get_value(event, "away_team", "away_team_name", "away", "away_name")
    if home is None:
        home = get_value(teams, "home", "home_team")
    if away is None:
        away = get_value(teams, "away", "away_team")
    if isinstance(home, dict):
        home = get_value(home, "name", "short_name", "team_name")
    if isinstance(away, dict):
        away = get_value(away, "name", "short_name", "team_name")
    return str(home or ""), str(away or "")


# Bounded fixture search: constrain the horizon, cap pagination, and avoid
# one detail request per candidate when the list response already has teams.
from datetime import datetime, timezone

def find_fixtures(home_name: str, away_name: str) -> list[dict]:
    wanted_home, wanted_away = norm_name(home_name), norm_name(away_name)
    if not wanted_home or not wanted_away:
        return []

    today = datetime.now(timezone.utc).date()
    date_params = {
        "date_from": today.isoformat(),
        "date_to": (today + timedelta(days=45)).isoformat(),
    }
    candidates: dict[str, dict] = {}
    for team_query in (home_name, away_name):
        offset = 0
        for _page in range(3):  # hard ceiling: 600 rows per team query
            payload = api_get("events/", {
                **date_params, "team_name": team_query, "status": "upcoming",
                "limit": PAGE_SIZE, "offset": offset,
            })
            batch = rows_from(payload)
            for event in batch:
                event_id = get_value(event, "id", "event_id")
                if event_id is not None:
                    candidates.setdefault(str(event_id), event)
            if len(batch) < PAGE_SIZE:
                break
            offset += len(batch)

    matches, detail_lookups = [], 0
    for event_id, summary in candidates.items():
        home, away = event_sides(summary)
        # List rows normally include both teams; only fetch details when absent.
        if not home or not away:
            if detail_lookups >= 30:
                continue
            detail_lookups += 1
            try:
                detail = api_get(f"events/{event_id}/")
            except BSDAPIError:
                continue
            if isinstance(detail, dict) and isinstance(detail.get("event"), dict):
                detail = detail["event"]
            if isinstance(detail, dict):
                home, away = event_sides(detail)
                if not home or not away:
                    continue
                summary = detail

        if norm_name(home) != wanted_home or norm_name(away) != wanted_away:
            continue
        matches.append({
            "id": get_value(summary, "id", "event_id") or event_id,
            "home_team": home,
            "away_team": away,
            "date": get_value(summary, "event_date", "date", "kickoff_at"),
            "league": get_value(summary, "league_name", "league"),
            "status": get_value(summary, "status"),
        })

    return sorted(matches, key=lambda x: str(x.get("date") or ""))


def find_archived_fixtures(home_name: str, away_name: str) -> list[dict]:
    """Search upcoming and historical event snapshots in the local GitHub archive."""
    wanted_home, wanted_away = norm_name(home_name), norm_name(away_name)
    if not wanted_home or not wanted_away or not DATA_ROOT.exists():
        return []
    found, seen = [], set()
    for event_file in sorted(DATA_ROOT.rglob("events.json.gz")):
        events = read_gzip_json(event_file)
        if not isinstance(events, list):
            continue
        is_upcoming = event_file.parent.name == "upcoming"
        odds_dir = event_file.parent / "odds"
        for event in events:
            if not isinstance(event, dict):
                continue
            home, away = event_sides(event)
            if norm_name(home) != wanted_home or norm_name(away) != wanted_away:
                continue
            event_id = get_value(event, "id", "event_id")
            if event_id is None or str(event_id) in seen:
                continue
            if not is_upcoming and not (odds_dir / f"{event_id}.json.gz").exists():
                continue
            seen.add(str(event_id))
            found.append({"id": event_id, "home_team": home, "away_team": away,
                "date": get_value(event, "event_date", "date", "kickoff_at"),
                "league": event_league_name(event),
                "status": get_value(event, "status"),
                "archive_type": "upcoming" if is_upcoming else "historical"})
    return sorted(found, key=lambda item: str(item.get("date") or ""), reverse=True)


def get_archived_consensus_1x2(event_id: int | str) -> dict:
    """Read consensus odds from upcoming snapshots or historical odds rows."""
    snapshot = read_gzip_json(DATA_ROOT / "upcoming" / "odds" / f"{event_id}.json.gz")
    for odds_file in DATA_ROOT.rglob(f"odds/{event_id}.json.gz"):
        rows = read_gzip_json(odds_file)
        if not isinstance(rows, list):
            continue
        prices = {}
        for row in rows:
            if not isinstance(row, dict) or row.get("market") != "1x2":
                continue
            if row.get("bookmaker_slug") not in (None, "consensus"):
                continue
            outcome = str(row.get("outcome", "")).upper()
            if outcome in ("HOME", "DRAW", "AWAY"):
                value = row.get("opening_decimal_odds")
                if value is not None:
                    prices[outcome] = value
        if all(k in prices for k in ("HOME", "DRAW", "AWAY")):
            return {"home": prices["HOME"], "draw": prices["DRAW"], "away": prices["AWAY"]}
    return {"home": None, "draw": None, "away": None}


def _odds_identity(row: dict) -> str:
    """Stable identity for one market selection, including period and line."""
    market = str(row.get("market") or "").strip().lower()
    outcome = str(row.get("outcome") or "").strip().lower()
    period = str(get_value(row, "period", "time_period", "market_period") or "full_time").strip().lower()
    line = get_value(row, "line", "handicap", "total")
    push = str(row.get("push") or "").strip().lower()
    if line is not None:
        try:
            line = format(Decimal(str(line)).normalize(), "f")
        except (InvalidOperation, ValueError):
            line = str(line).strip().lower()
    else:
        line = ""
    return json.dumps([market, period, line, outcome, push], ensure_ascii=False, separators=(",", ":"))


def _consensus_rows(rows: Any, price_field: str) -> dict[str, dict]:
    """Map consensus odds rows to market-selection identities."""
    result = {}
    if not isinstance(rows, list):
        return result
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("bookmaker_slug") not in (None, "consensus"):
            continue
        if not row.get("market") or not row.get("outcome"):
            continue
        price = row.get(price_field)
        try:
            price = float(price)
        except (TypeError, ValueError):
            continue
        if price <= 1:
            continue
        identity = _odds_identity(row)
        result[identity] = {
            "market": str(row.get("market")),
            "period": str(get_value(row, "period", "time_period", "market_period") or "full_time"),
            "line": get_value(row, "line", "handicap", "total"),
            "outcome": str(row.get("outcome")),
            "price": price,
        }
    return result


def get_archived_market_odds(event_id: int | str, archive_type: str = "upcoming") -> dict[str, dict]:
    """Read all archived consensus market selections for a fixture."""
    if archive_type == "upcoming":
        path = DATA_ROOT / "upcoming" / "odds" / f"{event_id}.json.gz"
        payload = read_gzip_json(path)
        if isinstance(payload, list):
            return _consensus_rows(payload, "opening_decimal_odds")
        # Summary-only legacy snapshots do not contain a verifiable opening price.
        return {}

    for odds_file in DATA_ROOT.rglob(f"{event_id}.json.gz"):
        if odds_file.parent.name != "odds":
            continue
        rows = read_gzip_json(odds_file)
        return _consensus_rows(rows, "opening_decimal_odds")
    return {}


@lru_cache(maxsize=1)
def historical_market_index() -> tuple[list[dict], dict]:
    """Index archived matches, merging duplicate snapshots by event ID.

    Overlapping archive windows can contain the same fixture more than once.
    Prefer the snapshot with the most complete score data, while merging
    available opening-market selections from every copy.
    """
    by_event: dict[str, dict] = {}
    stats = {"event_files": 0, "events_seen": 0, "indexed": 0, "market_selections": 0}
    if not DATA_ROOT.exists():
        return [], stats

    for event_file in sorted(DATA_ROOT.rglob("events.json.gz")):
        if event_file.parent.name == "upcoming":
            continue
        events = read_gzip_json(event_file)
        if not isinstance(events, list):
            continue
        stats["event_files"] += 1
        odds_dir = event_file.parent / "odds"

        for event in events:
            if not isinstance(event, dict):
                continue
            event_id = get_value(event, "id", "event_id")
            if event_id is None:
                continue
            event_key = str(event_id)
            stats["events_seen"] += 1

            ft_home, ft_away = score_pair(event, "ft")
            ht_home, ht_away = score_pair(event, "ht")
            score_fields = sum(value is not None for value in (ft_home, ft_away, ht_home, ht_away))
            status = str(get_value(event, "status") or "").strip().lower()
            completed = status in {"finished", "complete", "completed", "ended", "ft", "full_time"}
            candidate = {
                "event_id": event_id,
                "date": get_value(event, "event_date", "date", "kickoff_at"),
                "league": event_league_name(event),
                "home_team": event_sides(event)[0],
                "away_team": event_sides(event)[1],
                "home_score": ft_home,
                "away_score": ft_away,
                "half_time_home_score": ht_home,
                "half_time_away_score": ht_away,
                "status": get_value(event, "status"),
                "_score_fields": score_fields,
                "_completed": completed,
                "markets": {},
            }

            existing = by_event.get(event_key)
            if existing is None:
                by_event[event_key] = candidate
                existing = candidate
            else:
                # Retain the better score/status snapshot; fill other metadata
                # from duplicate snapshots without replacing populated values.
                old_rank = (existing["_score_fields"], existing["_completed"])
                new_rank = (candidate["_score_fields"], candidate["_completed"])
                if new_rank > old_rank:
                    old_markets = existing["markets"]
                    existing.update(candidate)
                    existing["markets"] = old_markets
                for field in ("date", "league", "home_team", "away_team", "status"):
                    if existing.get(field) in (None, "") and candidate.get(field) not in (None, ""):
                        existing[field] = candidate[field]

            rows = read_gzip_json(odds_dir / f"{event_id}.json.gz")
            # Keep opening and closing prices as distinct columns. The market
            # identity remains paired with its own outcome/period/line.
            for price_type, price_field in (
                ("opening", "opening_decimal_odds"),
                ("closing", "closing_decimal_odds"),
            ):
                prices = _consensus_rows(rows, price_field)
                for identity, price in prices.items():
                    # Keep opening keys unchanged for the existing match-ranking
                    # workflow; closing prices use a separate, collision-safe key.
                    column_identity = identity if price_type == "opening" else f"{identity}::closing"
                    existing["markets"].setdefault(
                        column_identity,
                        {**price, "price_type": price_type},
                    )

    matches = []
    for item in by_event.values():
        item.pop("_score_fields", None)
        item.pop("_completed", None)
        if not item["markets"]:
            continue
        stats["indexed"] += 1
        stats["market_selections"] += len(item["markets"])
        matches.append(item)

    matches.sort(key=lambda item: str(item.get("date") or ""), reverse=True)
    return matches, stats

def rank_historical_market_matches(
    current_markets: dict[str, dict],
    exclude_event_id: int | str | None = None,
) -> tuple[list[dict], dict]:
    """Rank historical matches by mean per-selection price similarity.

    A missing historical selection scores zero. For a matched selection,
    similarity is 1 - relative price difference, using the larger price as
    denominator. The final percentage is averaged over every selection in
    the selected fixture, so missing markets reduce the score.
    """
    history, stats = historical_market_index()
    if not current_markets:
        return [], stats
    ranked = []
    total = len(current_markets)
    for item in history:
        if exclude_event_id is not None and str(item.get("event_id")) == str(exclude_event_id):
            continue
        old = item["markets"]
        scores = []
        matched = 0
        for identity, current in current_markets.items():
            previous = old.get(identity)
            if previous is None:
                scores.append(0.0)
                continue
            matched += 1
            denominator = max(current["price"], previous["price"])
            score = 1.0 - abs(current["price"] - previous["price"]) / denominator
            scores.append(max(0.0, score) * 100.0)
        similarity = sum(scores) / total if total else 0.0
        if matched:
            ranked.append({
                **{k: v for k, v in item.items() if k != "markets"},
                "similarity_pct": round(similarity, 2),
                "matched_selections": matched,
                "total_selections": total,
                "coverage_pct": round(matched / total * 100.0, 2),
            })
    ranked.sort(key=lambda x: (x["similarity_pct"], x["matched_selections"], str(x.get("date") or "")), reverse=True)
    return ranked, stats


def clear_archive_caches() -> None:
    """Clear every cached archive index (league catalogue, team names, market index)."""
    for cached in (archived_league_lookup, historical_index, historical_market_index, archived_team_names):
        try:
            cached.cache_clear()
        except AttributeError:
            pass
