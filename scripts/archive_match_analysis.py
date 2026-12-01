#!/usr/bin/env python3
"""Separate, resumable collector for free BSD match-analysis data.

Reads fixture IDs from the existing local archive and writes only below
data/football/analysis. The associated workflow is manual-dispatch only.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests

BASE_URL = "https://sports.bzzoiro.com/api/v2/"
FINISHED = {"finished", "complete", "completed", "ended", "ft", "full_time"}
RETRYABLE = {408, 425, 500, 502, 503, 504}


class BudgetStop(RuntimeError):
    pass


class APIError(RuntimeError):
    pass


def now_utc():
    return datetime.now(timezone.utc)


def iso_now():
    return now_utc().isoformat()


def read_gzip(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, EOFError, json.JSONDecodeError):
        return None


def write_gzip(path, payload):
    import io
    path.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(buffer.getvalue())
    temporary.replace(path)


def rows_from(payload):
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        for key in ("results", "data", "events", "odds", "lineups", "incidents"):
            value = payload.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
    return []


def event_id_of(event):
    return event.get("id") or event.get("event_id")


def team_id_of(event, side):
    direct = event.get(f"{side}_team_id") or event.get(f"{side}_id")
    if direct not in (None, ""):
        return direct
    value = event.get(f"{side}_team") or event.get(side)
    if isinstance(value, dict):
        return value.get("id") or value.get("team_id")
    return None


def kickoff_of(event):
    raw = event.get("event_date") or event.get("date") or event.get("kickoff_at")
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def status_of(event):
    return str(event.get("status") or "").strip().lower()


def parse_remaining(header):
    if not header:
        return None
    match = re.search(r'(?:^|[;,])\s*r\s*=\s*(\d+)', header)
    return int(match.group(1)) if match else None


class BSDClient:
    def __init__(self, token, max_requests, reserve_remaining):
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Token {token}",
            "Accept": "application/json",
            "User-Agent": "BSD-arch-analysis/1.0 (free-plan archive)",
        })
        self.max_requests = max_requests
        self.reserve_remaining = reserve_remaining
        self.request_count = 0
        self.remaining = None
        self.rate_header_seen = False

    def get(self, path, params=None):
        if self.request_count >= self.max_requests:
            raise BudgetStop(f"Run request cap reached ({self.max_requests}).")
        if self.remaining is not None and self.remaining <= self.reserve_remaining:
            raise BudgetStop(f"BSD remaining quota {self.remaining}; reserve {self.reserve_remaining}.")
        url = urljoin(BASE_URL, path.lstrip("/"))
        for attempt in range(4):
            try:
                response = self.session.get(url, params=params or {}, timeout=35)
                self.request_count += 1
                rate_header = response.headers.get("RateLimit")
                if rate_header:
                    self.rate_header_seen = True
                    parsed = parse_remaining(rate_header)
                    if parsed is not None:
                        self.remaining = parsed

                if response.status_code == 429:
                    try:
                        detail = response.json()
                    except ValueError:
                        detail = {}
                    if detail.get("code") == "taster_exhausted":
                        raise BudgetStop("BSD daily free quota exhausted; stopped.")
                    if attempt == 3:
                        raise APIError(f"HTTP 429: {detail}")
                    delay = float(response.headers.get("Retry-After", "1") or 1)
                    time.sleep(max(1, min(delay, 15)))
                    continue
                if response.status_code in RETRYABLE:
                    if attempt == 3:
                        raise APIError(f"Temporary HTTP {response.status_code}")
                    time.sleep(min(2 ** attempt, 12))
                    continue
                if response.status_code >= 400:
                    try:
                        detail = response.json()
                    except ValueError:
                        detail = response.text[:300]
                    raise APIError(f"HTTP {response.status_code}: {detail}")
                if not self.rate_header_seen:
                    raise BudgetStop("BSD RateLimit header absent; stopped after the first request for safety.")
                return response.json()
            except (requests.Timeout, requests.ConnectionError) as exc:
                self.request_count += 1
                if attempt == 3:
                    raise APIError(str(exc)) from exc
                time.sleep(min(2 ** attempt, 12))
        raise APIError("Retry limit exceeded")


def load_events(root):
    best = {}
    for path in sorted(root.glob("*/events.json.gz")):
        payload = read_gzip(path)
        if not isinstance(payload, list):
            continue
        for event in payload:
            if not isinstance(event, dict):
                continue
            event_id = event_id_of(event)
            if event_id is None:
                continue
            key = str(event_id)
            rank = (
                int(event.get("home_score") is not None) + int(event.get("away_score") is not None),
                int(team_id_of(event, "home") is not None),
                int(team_id_of(event, "away") is not None),
                int(status_of(event) in FINISHED),
            )
            previous = best.get(key)
            if previous is None or rank > previous[0]:
                best[key] = (rank, event)
    return [value[1] for value in best.values()]


def section_due(section, now, ttl_hours):
    if not isinstance(section, dict) or not section.get("retrieved_at_utc"):
        return True
    try:
        stamp = datetime.fromisoformat(str(section["retrieved_at_utc"]).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return now - stamp >= timedelta(hours=ttl_hours)
    except ValueError:
        return True


def candidate_missing_count(event, existing, now):
    """Count only due sections that apply to this fixture's current state.

    Finished matches need stats/incidents; upcoming matches need lineups,
    predictions and consensus odds. Unsupported endpoints are not treated as
    missing, so completed fixtures are not selected forever.
    """
    sections = existing.get("sections", {}) if isinstance(existing, dict) else {}
    missing = int(section_due(sections.get("details"), now, 24))
    missing += int(section_due(sections.get("availability"), now, 12))

    availability_section = sections.get("availability")
    availability_data = (
        availability_section.get("data", {})
        if isinstance(availability_section, dict) else {}
    )
    available = (
        availability_data.get("available", {})
        if isinstance(availability_data, dict) else {}
    )
    if not isinstance(available, dict):
        available = {}

    kickoff = kickoff_of(event)
    finished = status_of(event) in FINISHED or (
        kickoff is not None
        and now - kickoff > timedelta(hours=3)
        and event.get("home_score") is not None
        and event.get("away_score") is not None
    )

    if finished:
        applicable = (("stats", 24), ("incidents", 24))
    else:
        lineup_ttl = 6
        if kickoff and kickoff - now <= timedelta(hours=24):
            lineup_ttl = 2
        applicable = (("lineups", lineup_ttl), ("prediction", 12), ("odds", 4))

    for name, ttl in applicable:
        if available.get(name):
            missing += int(section_due(sections.get(name), now, ttl))
    return missing


def section_record(data, available=True, error=None):
    return {
        "retrieved_at_utc": iso_now(),
        "available": bool(available),
        "data": data,
        "error": error,
    }


def collect(args):
    root = Path(args.output_dir)
    analysis = root / "analysis"
    matches_dir = analysis / "matches"
    teams_dir = analysis / "teams"
    odds_history_dir = analysis / "odds_history"
    state_path = analysis / "collection_state.json.gz"
    token = os.environ.get("BSD_API_KEY", "").strip()
    if not token:
        raise SystemExit("BSD_API_KEY GitHub secret is missing.")

    state = read_gzip(state_path) or {}
    client = BSDClient(token, args.max_requests, args.reserve_remaining)
    now = now_utc()
    events = load_events(root)
    candidates = []
    for event in events:
        event_id = event_id_of(event)
        if event_id is None or status_of(event) in {"cancelled", "canceled", "postponed", "abandoned"}:
            continue
        existing = read_gzip(matches_dir / f"{event_id}.json.gz") or {}
        missing = candidate_missing_count(event, existing, now)
        kickoff = kickoff_of(event)
        distance = abs((kickoff - now).total_seconds()) if kickoff else 10**12
        candidates.append((-missing, distance, event, existing))
    candidates.sort(key=lambda item: (item[0], item[1]))

    processed = 0
    endpoint_counts = {}
    failures = []
    stopped_reason = None

    def count(name):
        endpoint_counts[name] = endpoint_counts.get(name, 0) + 1

    def fetch_section(record, event_id, name, path, params=None, ttl=12):
        section = record.setdefault("sections", {}).get(name)
        if not section_due(section, now, ttl):
            return section
        try:
            payload = client.get(path, params)
            record["sections"][name] = section_record(payload, payload not in (None, {}, []))
        except BudgetStop:
            raise
        except Exception as exc:
            record["sections"][name] = section_record(
                section.get("data") if isinstance(section, dict) else None,
                False, str(exc),
            )
            failures.append({"event_id": event_id, "endpoint": name, "error": str(exc)})
        count(name)
        record["updated_at_utc"] = iso_now()
        write_gzip(matches_dir / f"{event_id}.json.gz", record)
        return record["sections"][name]

    try:
        for _, _, event, previous_record in candidates:
            if processed >= args.max_events:
                break
            event_id = event_id_of(event)
            record = previous_record if isinstance(previous_record, dict) else {}
            record.setdefault("event_id", event_id)
            record.setdefault("sections", {})
            record["event"] = event

            details_section = fetch_section(
                record, event_id, "details", f"events/{event_id}/", ttl=24,
            )
            details_data = details_section.get("data") if details_section else {}
            if isinstance(details_data, dict):
                details_event = details_data.get("event") if isinstance(details_data.get("event"), dict) else details_data
                analysis_event = {**event, **details_event}
            else:
                analysis_event = event
            record["event"] = analysis_event

            availability_section = fetch_section(
                record, event_id, "availability",
                f"events/{event_id}/availability/", ttl=args.availability_ttl_hours,
            )
            availability_data = availability_section.get("data") if availability_section else {}
            available = availability_data.get("available", {}) if isinstance(availability_data, dict) else {}
            kickoff = kickoff_of(analysis_event)
            finished = status_of(analysis_event) in FINISHED or (
                kickoff is not None and now - kickoff > timedelta(hours=3)
                and analysis_event.get("home_score") is not None and analysis_event.get("away_score") is not None
            )

            if available.get("stats") and finished:
                fetch_section(record, event_id, "stats", f"events/{event_id}/stats/",
                              ttl=args.finished_data_ttl_hours)
            if available.get("lineups") and not finished:
                lineup_ttl = args.lineup_ttl_hours
                if kickoff and kickoff - now <= timedelta(hours=24):
                    lineup_ttl = min(lineup_ttl, 2.0)
                fetch_section(record, event_id, "lineups", f"events/{event_id}/lineups/",
                              ttl=lineup_ttl)
            if available.get("prediction") and not finished:
                fetch_section(record, event_id, "prediction", f"events/{event_id}/prediction/",
                              ttl=args.prediction_ttl_hours)
            if available.get("incidents") and finished:
                fetch_section(record, event_id, "incidents", f"events/{event_id}/incidents/",
                              ttl=args.finished_data_ttl_hours)

            if available.get("odds") and not finished:
                odds_section = record.get("sections", {}).get("odds")
                if section_due(odds_section, now, args.odds_ttl_hours):
                    try:
                        payload = client.get("odds/", {
                            "event_id": event_id, "bookmaker_slug": "consensus",
                            "is_live": "false", "limit": 200, "offset": 0,
                        })
                        odds_rows = rows_from(payload)
                        record["sections"]["odds"] = section_record(odds_rows, bool(odds_rows))
                        snapshot = now.strftime("%Y%m%dT%H%M%SZ") + ".json.gz"
                        write_gzip(odds_history_dir / str(event_id) / snapshot, {
                            "event_id": event_id, "retrieved_at_utc": iso_now(),
                            "source": "BSD free consensus odds", "data": odds_rows,
                        })
                        count("odds")
                        write_gzip(matches_dir / f"{event_id}.json.gz", record)
                    except BudgetStop:
                        raise
                    except Exception as exc:
                        record["sections"]["odds"] = section_record(None, False, str(exc))
                        count("odds")
                        failures.append({"event_id": event_id, "endpoint": "odds", "error": str(exc)})
                        write_gzip(matches_dir / f"{event_id}.json.gz", record)

            # Team form and squad availability are current snapshots, so only
            # collect them for a future fixture; never attach today's data to old matches.
            if not finished:
                # Form and squad availability are cached once per team, not once per fixture.
                for side in ("home", "away"):
                    team_id = team_id_of(analysis_event, side)
                    if team_id in (None, ""):
                        continue
                    team_path = teams_dir / f"{team_id}.json.gz"
                    team_record = read_gzip(team_path) or {"team_id": team_id, "sections": {}}
                    for name, endpoint, params in (
                        ("form", f"teams/{team_id}/form/", {"last": 10}),
                        ("squad", f"teams/{team_id}/squad/", {"played_within_days": 90}),
                    ):
                        if not section_due(team_record["sections"].get(name), now, args.team_ttl_hours):
                            continue
                        try:
                            payload = client.get(endpoint, params)
                            team_record["sections"][name] = section_record(payload, payload not in (None, {}, []))
                        except BudgetStop:
                            raise
                        except Exception as exc:
                            team_record["sections"][name] = section_record(None, False, str(exc))
                            failures.append({"team_id": team_id, "endpoint": name, "error": str(exc)})
                        count(f"team_{name}")
                        team_record["updated_at_utc"] = iso_now()
                        write_gzip(team_path, team_record)

            record["updated_at_utc"] = iso_now()
            write_gzip(matches_dir / f"{event_id}.json.gz", record)
            processed += 1
            if processed % 5 == 0:
                print(json.dumps({
                    "processed_events": processed,
                    "api_requests": client.request_count,
                    "rate_limit_remaining": client.remaining,
                    "endpoint_counts": endpoint_counts,
                }, ensure_ascii=False), flush=True)

    except BudgetStop as exc:
        stopped_reason = str(exc)

    state.update({
        "last_run_at_utc": iso_now(),
        "last_run_requests": client.request_count,
        "last_rate_limit_remaining": client.remaining,
        "last_processed_events": processed,
        "last_endpoint_counts": endpoint_counts,
        "last_stopped_reason": stopped_reason,
        "last_failures": failures[-100:],
    })
    write_gzip(state_path, state)
    summary = {
        "processed_events": processed,
        "candidate_events": len(candidates),
        "api_requests": client.request_count,
        "rate_limit_remaining": client.remaining,
        "endpoint_counts": endpoint_counts,
        "failures": len(failures),
        "stopped_reason": stopped_reason,
        "archive_dir": str(analysis),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="data/football")
    parser.add_argument("--max-events", type=int, default=40)
    parser.add_argument("--max-requests", type=int, default=400)
    parser.add_argument("--reserve-remaining", type=int, default=1000)
    parser.add_argument("--availability-ttl-hours", type=float, default=12)
    parser.add_argument("--lineup-ttl-hours", type=float, default=6)
    parser.add_argument("--prediction-ttl-hours", type=float, default=12)
    parser.add_argument("--odds-ttl-hours", type=float, default=4)
    parser.add_argument("--finished-data-ttl-hours", type=float, default=24)
    parser.add_argument("--team-ttl-hours", type=float, default=24)
    args = parser.parse_args()
    if not 1 <= args.max_events <= 100:
        raise SystemExit("--max-events must be between 1 and 100")
    if not 1 <= args.max_requests <= 1000:
        raise SystemExit("--max-requests must be between 1 and 1000")
    if args.reserve_remaining < 500:
        raise SystemExit("--reserve-remaining must be at least 500")
    collect(args)


if __name__ == "__main__":
    main()
