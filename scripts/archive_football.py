#!/usr/bin/env python3
"""Archive BSD Football API v2 events and consensus odds as gzip JSON.

Request-saving rules (added):
  * A match is only checked after kickoff + MIN_MATCH_MINUTES. Matches still being played
    (or not started) cost no detail / odds request.
  * A match whose archived snapshot is already final (finished + score) is never fetched again.
  * Odds of a match are fetched once, after it finished (closing prices); the event is then
    recorded in fetch_state.json.gz so it is not fetched again.
  * League catalogue and the upcoming-fixture snapshot are refreshed only every N days / hours.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests

BASE_URL = "https://sports.bzzoiro.com/api/v2/"
PAGE_SIZE = 200
MIN_REQUEST_INTERVAL = 0.25
MAX_ATTEMPTS = 6
RETRYABLE_STATUS = {408, 425, 500, 502, 503, 504}

FINISHED_STATUSES = {"finished", "complete", "completed", "ended", "ft", "full_time"}
TERMINAL_STATUSES = {"cancelled", "canceled", "postponed", "abandoned", "awarded", "walkover"}
MIN_MATCH_MINUTES = 115      # a match cannot be over before kickoff + this many minutes
RECENT_HOURS = 36            # finished matches newer than this may still need their closing odds
STALE_HOURS = 72             # older matches without a result are not re-checked any more
CLOSING_GRACE_HOURS = 4      # stop waiting for closing odds this long after kickoff
STATE_FILE = "fetch_state.json.gz"
UPCOMING_WINDOW_DAYS = 3     # the upcoming list is fetched in windows, nearest days first
UPCOMING_CARRY_HOURS = 6     # keep a just-started fixture in the upcoming snapshot for this long


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--start-date", required=True, help="YYYY-MM-DD (UTC date)")
    p.add_argument("--end-date", required=True, help="YYYY-MM-DD (UTC date, inclusive)")
    p.add_argument("--max-events", type=int, default=10,
                   help="Safety cap for events processed in each date chunk (default: 1000)")
    p.add_argument("--output-dir", default="data/football")
    p.add_argument("--chunk-days", type=int, default=3, help="Initial chunk size; oversized chunks are split automatically")
    p.add_argument("--min-match-minutes", type=int, default=MIN_MATCH_MINUTES,
                   help="Minutes after kickoff before a match is checked for a result (default: 115)")
    p.add_argument("--leagues-every-days", type=float, default=7.0,
                   help="Refresh the league catalogue at most this often (default: 7 days)")
    p.add_argument("--upcoming-every-hours", type=float, default=6.0,
                   help="Refresh the upcoming-fixture snapshot at most this often (default: 6 hours)")
    p.add_argument("--upcoming-today-refresh-hours", type=float, default=12.0,
                   help="Re-fetch odds of today's upcoming fixtures at most this often (default: 12 hours)")
    p.add_argument("--daily-budget", type=int, default=600,
                   help="Once this many API requests were used today, optional work (league catalogue, "
                        "upcoming snapshot) is skipped; match results are always collected (default: 600)")
    return p.parse_args()


def valid_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid date {value!r}; expected YYYY-MM-DD") from exc


def get_value(item: dict, *keys: str):
    """Return the first non-empty value for the supplied event field aliases."""
    if not isinstance(item, dict):
        return None
    for key in keys:
        value = item.get(key)
        if value not in (None, ""):
            return value
    return None


CHANGES = {"data": 0}  # number of data files that really changed in this run


def atomic_gzip_json(path: Path, payload, track: bool = True) -> bool:
    """Write gzip JSON only when the content changed (and with a fixed gzip timestamp).

    Returns True when the file was written. This keeps quiet runs from producing byte-different
    files, so git sees no change and no commit is made.
    """
    import io

    if path.exists() and read_gzip_json(path) == payload:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as gz:
        gz.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    temp.write_bytes(buffer.getvalue())
    temp.replace(path)
    if track:
        CHANGES["data"] += 1
    return True


def read_gzip_json(path: Path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, EOFError, json.JSONDecodeError):
        return None


# ---------------------------------------------------------------------------
# Match-state helpers (decide whether an API request is worth spending)
# ---------------------------------------------------------------------------

def parse_kickoff(event: dict):
    raw = get_value(event, "event_date", "date", "kickoff_at")
    if not raw:
        return None
    text = str(raw).strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        try:
            parsed = datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def status_of(event: dict) -> str:
    return str(event.get("status") or "").strip().lower()


def score_known(event: dict) -> bool:
    return event.get("home_score") not in (None, "") and event.get("away_score") not in (None, "")


def is_final_snapshot(event: dict, now: datetime) -> bool:
    """True when an archived snapshot never needs to be fetched again."""
    status = status_of(event)
    if status in FINISHED_STATUSES and score_known(event):
        return True
    if status in TERMINAL_STATUSES:
        return True
    kickoff = parse_kickoff(event)
    return kickoff is not None and now - kickoff > timedelta(hours=STALE_HOURS)


def is_due(event: dict, now: datetime, minutes: int | None = None) -> bool:
    """True when the match could already be over (kickoff + minutes has passed)."""
    kickoff = parse_kickoff(event)
    if kickoff is None:
        return True
    return now >= kickoff + timedelta(minutes=MIN_MATCH_MINUTES if minutes is None else minutes)


def looks_finished(event: dict, now: datetime) -> bool:
    status = status_of(event)
    if status in FINISHED_STATUSES:
        return True
    if status:
        return False
    kickoff = parse_kickoff(event)
    return kickoff is None or now >= kickoff + timedelta(hours=3)


def has_closing_prices(rows) -> bool:
    return isinstance(rows, list) and any(
        isinstance(r, dict) and r.get("closing_decimal_odds") not in (None, "") for r in rows
    )


def hours_since(iso_text, now: datetime):
    try:
        then = datetime.fromisoformat(str(iso_text).replace("Z", "+00:00"))
    except ValueError:
        return None
    if then.tzinfo is None:
        then = then.replace(tzinfo=timezone.utc)
    return (now - then).total_seconds() / 3600.0


# ---------------------------------------------------------------------------
# Persistent state + archive lookups
# ---------------------------------------------------------------------------

def load_state(root: Path) -> dict:
    state = read_gzip_json(root / STATE_FILE)
    if not isinstance(state, dict):
        state = {}
    state.setdefault("odds_final", {})
    state.setdefault("upcoming_odds_refreshed", {})
    state.setdefault("requests_by_day", {})
    return state


def prune_state(state: dict, now: datetime):
    """Keep the state file small: drop old entries."""
    state["odds_final"] = {
        k: v for k, v in state["odds_final"].items() if (hours_since(v, now) or 0) < 90 * 24
    }
    state["upcoming_odds_refreshed"] = {
        k: v for k, v in state["upcoming_odds_refreshed"].items() if (hours_since(v, now) or 0) < 7 * 24
    }
    days = sorted(state["requests_by_day"])[-40:]
    state["requests_by_day"] = {d: state["requests_by_day"][d] for d in days}


def save_state(root: Path, state: dict):
    atomic_gzip_json(root / STATE_FILE, state)


def _event_score_rank(event: dict):
    """Rank snapshots so scored results beat unplayed fixtures."""
    score_keys = ("home_score", "away_score", "half_time_home_score", "half_time_away_score")
    score_count = sum(event.get(key) not in (None, "") for key in score_keys)
    status = str(event.get("status") or "").strip().lower()
    completed = status in FINISHED_STATUSES
    return score_count, int(completed)


def load_archived_events(root: Path) -> dict:
    """Best archived snapshot per event id across all dated folders."""
    best = {}
    for events_path in sorted(root.glob("*/events.json.gz")):
        if events_path.parent.name == "upcoming":
            continue
        events = read_gzip_json(events_path)
        if not isinstance(events, list):
            continue
        for event in events:
            if not isinstance(event, dict):
                continue
            event_id = event.get("id") or event.get("event_id")
            if event_id is None:
                continue
            key = str(event_id)
            if key not in best or _event_score_rank(event) > _event_score_rank(best[key]):
                best[key] = event
    return best


def load_odds_ids(root: Path) -> set:
    """Event ids that already have a historical odds file somewhere in the archive."""
    ids = set()
    suffix = ".json.gz"
    for path in root.glob("*/odds/*.json.gz"):
        if path.parent.parent.name == "upcoming":
            continue
        ids.add(path.name[: -len(suffix)])
    return ids


class BSDClient:
    def __init__(self, token: str):
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Token {token}",
            "Accept": "application/json",
            "User-Agent": "BSD-arch/1.0 (private research archive)",
        })
        self.last_request = 0.0
        self.request_count = 0
        self.last_truncated = False
        self.stats = {
            "detail_fetched": 0, "detail_reused_final": 0, "detail_skipped_not_due": 0,
            "odds_fetched": 0, "odds_skipped_unfinished": 0, "odds_skipped_final": 0,
        }

    def get(self, path: str, params=None):
        url = urljoin(BASE_URL, path.lstrip("/"))
        for attempt in range(MAX_ATTEMPTS):
            wait = MIN_REQUEST_INTERVAL - (time.monotonic() - self.last_request)
            if wait > 0:
                time.sleep(wait)
            try:
                response = self.session.get(url, params=params, timeout=45)
                self.last_request = time.monotonic()
                self.request_count += 1

                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After", "5")
                    try:
                        delay = max(1.0, float(retry_after))
                    except ValueError:
                        delay = 5.0
                    if attempt == MAX_ATTEMPTS - 1:
                        response.raise_for_status()
                    time.sleep(min(delay, 120))
                    continue

                if response.status_code in RETRYABLE_STATUS:
                    if attempt == MAX_ATTEMPTS - 1:
                        response.raise_for_status()
                    delay = min(2 ** attempt, 60)
                    print(
                        f"Temporary HTTP {response.status_code}; retrying in {delay}s "
                        f"(attempt {attempt + 1}/{MAX_ATTEMPTS})",
                        file=sys.stderr,
                    )
                    time.sleep(delay)
                    continue

                response.raise_for_status()
                return response.json()

            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
                self.last_request = time.monotonic()
                self.request_count += 1
                if attempt == MAX_ATTEMPTS - 1:
                    raise
                delay = min(2 ** attempt, 60)
                print(
                    f"Temporary network error: {exc}; retrying in {delay}s "
                    f"(attempt {attempt + 1}/{MAX_ATTEMPTS})",
                    file=sys.stderr,
                )
                time.sleep(delay)

        raise RuntimeError("Retry limit exceeded")

    def paginated(self, path: str, params: dict, max_items: int | None = None):
        """Fetch all pages; with max_items, stop as soon as enough rows were collected."""
        results = []
        offset = 0
        self.last_truncated = False
        while True:
            query = dict(params, limit=PAGE_SIZE, offset=offset)
            payload = self.get(path, query)
            if isinstance(payload, list):
                batch = payload
                has_more = len(batch) == PAGE_SIZE
            elif isinstance(payload, dict):
                batch = payload.get("results")
                if batch is None:
                    batch = payload.get("data", [])
                has_more = bool(payload.get("next")) or len(batch) == PAGE_SIZE
            else:
                raise RuntimeError(f"Unexpected API response type at {path}")
            if not isinstance(batch, list):
                raise RuntimeError(f"Expected a list in API response at {path}")
            results.extend(batch)
            if max_items is not None and len(results) >= max_items:
                self.last_truncated = has_more or len(results) > max_items
                break
            if not has_more or not batch:
                break
            offset += len(batch)
        return results


def archive_leagues(client: BSDClient, root: Path):
    """Cache the league catalogue so archived fixtures can resolve league_id to a name."""
    leagues = client.paginated("leagues/", {})
    if not isinstance(leagues, list):
        raise RuntimeError("Unexpected leagues response")
    atomic_gzip_json(root / "leagues.json.gz", leagues)
    print(json.dumps({"leagues_archived": len(leagues)}, ensure_ascii=False), flush=True)
    return len(leagues)


def archive_range(client: BSDClient, start: date, end: date, max_events: int, root: Path,
                  state: dict | None = None, archived: dict | None = None,
                  odds_ids: set | None = None, now: datetime | None = None,
                  min_match_minutes: int = MIN_MATCH_MINUTES):
    state = state if state is not None else load_state(root)
    archived = archived if archived is not None else load_archived_events(root)
    odds_ids = odds_ids if odds_ids is not None else load_odds_ids(root)
    now = now or datetime.now(timezone.utc)

    day_dir = root / f"{start.isoformat()}_{end.isoformat()}"
    changes_before = CHANGES["data"]
    all_events = client.paginated("events/", {
        "date_from": start.isoformat(),
        "date_to": end.isoformat(),
    })
    total_events = len(all_events)
    if total_events > max_events:
        if start == end:
            raise RuntimeError(
                f"{start}: {total_events} events exceed the per-chunk cap of {max_events}; "
                "reduce --chunk-days or increase --max-events."
            )
        midpoint = start + timedelta(days=(end - start).days // 2)
        print(
            f"Splitting {start}..{end} ({total_events} events) at {midpoint}",
            flush=True,
        )
        left = archive_range(client, start, midpoint, max_events, root, state, archived, odds_ids, now, min_match_minutes)
        right = archive_range(client, midpoint + timedelta(days=1), end, max_events, root, state, archived, odds_ids, now, min_match_minutes)
        return {
            "date_from": start.isoformat(),
            "date_to": end.isoformat(),
            "events_total_from_api": total_events,
            "split": True,
            "children": [left, right],
        }

    # The list endpoint is a fixture index. Scores (especially half-time)
    # are documented on the per-event detail endpoint. A detail request is only spent on
    # matches that could already be over and whose archived snapshot is not final yet.
    events = []
    detail_failures = []
    for summary in all_events:
        event_id = summary.get("id") or summary.get("event_id")
        if event_id is None:
            events.append(summary)
            detail_failures.append({"event": summary, "error": "Event has no id"})
            continue
        previous = archived.get(str(event_id))
        if previous is not None and is_final_snapshot(previous, now):
            events.append({**summary, **previous})
            client.stats["detail_reused_final"] += 1
            continue
        if not is_due(summary, now, min_match_minutes):
            events.append(summary if previous is None else {**previous, **summary})
            client.stats["detail_skipped_not_due"] += 1
            continue
        try:
            detail = client.get(f"events/{event_id}/")
            client.stats["detail_fetched"] += 1
            if isinstance(detail, dict) and isinstance(detail.get("event"), dict):
                detail = detail["event"]
            if isinstance(detail, dict):
                events.append({**summary, **detail})
            else:
                events.append(summary)
                detail_failures.append({"event_id": event_id, "error": "Unexpected event detail response"})
        except Exception as exc:
            events.append(summary)
            detail_failures.append({"event_id": event_id, "error": str(exc)})
            print(f"Event detail collection failed for {event_id}: {exc}", file=sys.stderr)

    atomic_gzip_json(day_dir / "events.json.gz", events)
    completed, skipped, deferred, failures = [], [], [], []
    for event in events:
        event_id = event.get("id")
        if event_id is None:
            failures.append({"event": event, "error": "Event has no id"})
            continue
        event_key = str(event_id)
        odds_path = day_dir / "odds" / f"{event_id}.json.gz"

        # 1) Unfinished matches: no odds request (closing prices only exist after the match).
        if not looks_finished(event, now):
            client.stats["odds_skipped_unfinished"] += 1
            deferred.append(event_key)
            continue

        # 2) Already archived and either marked final or too old to matter.
        kickoff = parse_kickoff(event)
        recent = kickoff is None or now - kickoff <= timedelta(hours=RECENT_HOURS)
        exists = event_key in odds_ids or odds_path.exists()
        if exists and (event_key in state["odds_final"] or not recent):
            skipped.append(event_key)
            client.stats["odds_skipped_final"] += 1
            continue

        # 3) Reuse odds from an earlier unsplit archive with the same date range.
        legacy_path = root / f"{args_start}_{args_end}" / "odds" / f"{event_id}.json.gz"
        if not exists and legacy_path.exists() and legacy_path != odds_path:
            odds_path.parent.mkdir(parents=True, exist_ok=True)
            import shutil
            shutil.copy2(legacy_path, odds_path)
            CHANGES["data"] += 1
            odds_ids.add(event_key)
            skipped.append(event_key)
            continue

        # 4) Finished match without final odds: fetch once.
        try:
            odds = client.paginated("odds/", {"event_id": event_id})
            client.stats["odds_fetched"] += 1
            atomic_gzip_json(odds_path, odds)
            odds_ids.add(event_key)
            completed.append(event_key)
            grace_over = kickoff is None or now >= kickoff + timedelta(hours=CLOSING_GRACE_HOURS)
            if has_closing_prices(odds) or grace_over:
                state["odds_final"][event_key] = now.isoformat()
        except Exception as exc:
            failures.append({"event_id": event_id, "error": str(exc)})
            print(f"Odds collection failed for event {event_id}: {exc}", file=sys.stderr)

    manifest = {
        "api": "BSD Football API v2",
        "date_from": start.isoformat(),
        "date_to": end.isoformat(),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "events_total_from_api": total_events,
        "events_archived": len(events),
        "events_truncated_by_cap": False,
        "max_events_cap": max_events,
        "odds_completed_event_ids": completed,
        "odds_skipped_existing_event_ids": skipped,
        "odds_deferred_unfinished_event_ids": deferred,
        "failures": failures,
        "event_detail_failures": detail_failures,
        "event_details_fetched": len(events) - len(detail_failures),
        "api_requests": client.request_count,
        "odds_scope": "Free-plan consensus odds; not bookmaker-level tick history",
    }
    manifest_path = day_dir / "manifest.json.gz"
    if CHANGES["data"] > changes_before or not manifest_path.exists():
        atomic_gzip_json(manifest_path, manifest, track=False)
    result = {
        "date_from": start.isoformat(),
        "date_to": end.isoformat(),
        "events_total_from_api": total_events,
        "events_archived": len(events),
        "odds_completed": len(completed),
        "odds_skipped": len(skipped),
        "odds_deferred_unfinished": len(deferred),
        "failures": len(failures) + len(detail_failures),
        "event_details_fetched": len(events) - len(detail_failures),
        "event_detail_failures": len(detail_failures),
        "output": str(day_dir),
    }
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return result


def main():
    global args_start, args_end, MIN_MATCH_MINUTES
    args = parse_args()
    start, end = valid_date(args.start_date), valid_date(args.end_date)
    if end < start:
        raise SystemExit("--end-date must be on or after --start-date")
    if args.max_events < 1 or args.max_events > 1000:
        raise SystemExit("--max-events must be between 1 and 1000")
    if args.chunk_days < 1 or args.chunk_days > 31:
        raise SystemExit("--chunk-days must be between 1 and 31")
    MIN_MATCH_MINUTES = args.min_match_minutes

    token = os.environ.get("BSD_API_KEY", "").strip()
    if not token:
        raise SystemExit("Missing BSD_API_KEY environment variable (configure it as a GitHub Actions secret).")

    args_start, args_end = start.isoformat(), end.isoformat()
    client = BSDClient(token)
    root = Path(args.output_dir)
    now = datetime.now(timezone.utc)
    state = load_state(root)
    archived = load_archived_events(root)
    odds_ids = load_odds_ids(root)
    today_key = now.date().isoformat()
    used_before = int(state["requests_by_day"].get(today_key, 0))

    def _state_fingerprint():
        return json.dumps({k: v for k, v in state.items() if k != "requests_by_day"}, sort_keys=True)

    fingerprint_before = _state_fingerprint()

    try:
        _run(client, args, start, end, root, now, state, archived, odds_ids, used_before)
    finally:
        # Persist what was learned (and today's request count) even if a later step failed.
        state["requests_by_day"][today_key] = used_before + client.request_count
        prune_state(state, now)
        # Quiet runs (only list requests, nothing changed) do not rewrite the state file, so no
        # commit is made; their few requests are then not added to the daily counter.
        if CHANGES["data"] > 0 or _state_fingerprint() != fingerprint_before or not (root / STATE_FILE).exists():
            save_state(root, state)


def _run(client, args, start, end, root, now, state, archived, odds_ids, used_today=0):
    leagues_error = None
    leagues_count = None
    leagues_age = hours_since(state.get("leagues_refreshed_at"), now)
    leagues_file = root / "leagues.json.gz"
    optional_ok = used_today < args.daily_budget
    if not optional_ok:
        print(json.dumps({"optional_requests_skipped": "daily budget reached", "used_today": used_today,
                          "daily_budget": args.daily_budget}), flush=True)
    if not optional_ok:
        pass
    elif leagues_file.exists() and leagues_age is not None and leagues_age < args.leagues_every_days * 24:
        print(json.dumps({"leagues_skipped": True, "age_hours": round(leagues_age, 1)}), flush=True)
    else:
        try:
            leagues_count = archive_leagues(client, root)
            state["leagues_refreshed_at"] = now.isoformat()
        except Exception as exc:
            # Keep the last known league catalogue; fixture/odds collection can continue.
            leagues_error = str(exc)
            print(f"League catalogue refresh failed; retaining previous snapshot: {exc}", file=sys.stderr)
    chunks = []
    cursor = start
    while cursor <= end:
        chunk_end = min(cursor + timedelta(days=args.chunk_days - 1), end)
        chunks.append(archive_range(client, cursor, chunk_end, args.max_events, root,
                                    state, archived, odds_ids, now, args.min_match_minutes))
        cursor = chunk_end + timedelta(days=1)

    def leaf_totals(items):
        totals = {"events_archived": 0, "failures": 0, "leaf_chunks": 0}
        for item in items:
            if item.get("split"):
                child = leaf_totals(item.get("children", []))
                for key in totals:
                    totals[key] += child[key]
            else:
                totals["events_archived"] += item.get("events_archived", 0)
                totals["failures"] += item.get("failures", 0)
                totals["leaf_chunks"] += 1
        return totals

    totals = leaf_totals(chunks)
    failures = totals["failures"]
    summary = {
        "api": "BSD Football API v2",
        "date_from": start.isoformat(),
        "date_to": end.isoformat(),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "chunk_days_requested": args.chunk_days,
        "events_total_from_api": sum(item.get("events_total_from_api", 0) for item in chunks),
        "events_archived": totals["events_archived"],
        "leaf_chunks": totals["leaf_chunks"],
        "failures": failures,
        "api_requests": client.request_count,
        "leagues_snapshot_updated": leagues_error is None and leagues_count is not None,
        "leagues_count": leagues_count,
        "leagues_error": leagues_error,
        "chunks": chunks,
    }
    summary_dir = root / f"{args_start}_{args_end}"
    upcoming_error = None
    upcoming_ran = used_today + client.request_count < args.daily_budget
    if upcoming_ran:
        try:
            archive_upcoming(client, root, state=state, now=now, every_hours=args.upcoming_every_hours,
                             today_refresh_hours=args.upcoming_today_refresh_hours,
                             request_limit=max(args.daily_budget - used_today, client.request_count))
        except Exception as exc:
            upcoming_error = exc
            print(f"Upcoming snapshot collection failed: {exc}", file=sys.stderr)
    else:
        print(json.dumps({"upcoming_skipped_daily_budget": True,
                          "used_today": used_today + client.request_count}), flush=True)

    # Record the complete run count, including the upcoming-fixture refresh.
    summary["api_requests"] = client.request_count
    summary["request_savings"] = dict(client.stats)
    summary["upcoming_snapshot_updated"] = upcoming_ran and upcoming_error is None
    summary["api_requests_used_today"] = used_today + client.request_count
    if upcoming_error:
        summary["upcoming_error"] = str(upcoming_error)
    run_manifest_path = summary_dir / "run_manifest.json.gz"
    if CHANGES["data"] > 0 or not run_manifest_path.exists():
        atomic_gzip_json(run_manifest_path, summary, track=False)
    print(json.dumps({
        "events_total_from_api": summary["events_total_from_api"],
        "events_archived": summary["events_archived"],
        "failures": failures,
        "api_requests": client.request_count,
        "request_savings": client.stats,
        "chunks": totals["leaf_chunks"],
        "upcoming_snapshot_updated": upcoming_ran and upcoming_error is None,
        "api_requests_used_today": used_today + client.request_count,
        "summary": str(summary_dir / "run_manifest.json.gz"),
    }, ensure_ascii=False))

    if failures:
        raise SystemExit(1)
    if upcoming_error:
        raise SystemExit(1)

    deduplicate_archive(root)


def deduplicate_archive(root: Path):
    """Keep one physical event snapshot across dated folders and one odds file."""
    import shutil

    snapshots = {}
    for events_path in sorted(root.glob("*/events.json.gz")):
        if events_path.parent.name == "upcoming":
            continue
        try:
            with gzip.open(events_path, "rt", encoding="utf-8") as f:
                events = json.load(f)
        except (OSError, EOFError, json.JSONDecodeError) as exc:
            print(f"Cannot inspect {events_path}: {exc}", file=sys.stderr)
            continue
        if not isinstance(events, list):
            continue

        retrieved_at = ""
        manifest_path = events_path.parent / "manifest.json.gz"
        if manifest_path.exists():
            try:
                with gzip.open(manifest_path, "rt", encoding="utf-8") as f:
                    retrieved_at = str(json.load(f).get("retrieved_at_utc") or "")
            except (OSError, EOFError, json.JSONDecodeError, AttributeError):
                pass

        for index, event in enumerate(events):
            if not isinstance(event, dict):
                continue
            event_id = event.get("id") or event.get("event_id")
            if event_id is None:
                continue
            event_id = str(event_id)
            candidate = {
                "path": events_path, "index": index, "rank": _event_score_rank(event),
                "retrieved_at": retrieved_at,
            }
            previous = snapshots.get(event_id)
            if previous is None or (candidate["rank"], candidate["retrieved_at"]) > (
                previous["rank"], previous["retrieved_at"]
            ):
                snapshots[event_id] = candidate

    for events_path in sorted(root.glob("*/events.json.gz")):
        if events_path.parent.name == "upcoming":
            continue
        try:
            with gzip.open(events_path, "rt", encoding="utf-8") as f:
                events = json.load(f)
        except (OSError, EOFError, json.JSONDecodeError):
            continue
        if not isinstance(events, list):
            continue
        filtered = []
        for event in events:
            if not isinstance(event, dict):
                filtered.append(event)
                continue
            event_id = event.get("id") or event.get("event_id")
            if event_id is None:
                filtered.append(event)
                continue
            winner = snapshots.get(str(event_id))
            if winner is None or winner["path"] == events_path:
                filtered.append(event)
        if len(filtered) != len(events):
            atomic_gzip_json(events_path, filtered)

    # Consolidate odds beside the winning event before removing duplicate copies.
    for event_id, winner in snapshots.items():
        target = winner["path"].parent / "odds" / f"{event_id}.json.gz"
        candidates = list(root.glob(f"*/odds/{event_id}.json.gz"))
        if not target.exists() and candidates:
            source = max(candidates, key=lambda p: p.stat().st_mtime)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        for candidate in candidates:
            if candidate != target and candidate.exists():
                candidate.unlink()

    print(json.dumps({"archive_deduplication": "completed", "unique_events": len(snapshots)}), flush=True)


def archive_upcoming(client: BSDClient, root: Path, horizon_days: int = 45, max_events: int = 500,
                     state: dict | None = None, now: datetime | None = None, every_hours: float = 6.0,
                     today_refresh_hours: float = 12.0, request_limit: int | None = None):
    """Persist upcoming fixtures and their current consensus odds for app-side lookup."""
    state = state if state is not None else load_state(root)
    now = now or datetime.now(timezone.utc)
    out = root / "upcoming"

    # The upcoming list rarely changes: refresh it at most every `every_hours` hours.
    age = hours_since(state.get("upcoming_listed_at"), now)
    if (out / "events.json.gz").exists() and age is not None and age < every_hours:
        print(json.dumps({"upcoming_skipped": True, "age_hours": round(age, 1)}), flush=True)
        return {"events": 0, "odds_refreshed": 0, "odds_skipped": 0, "failures": 0, "skipped": True}

    changes_before = CHANGES["data"]
    today = now.date()
    end = today + timedelta(days=horizon_days)
    # The API lists events NEWEST FIRST, so cutting the list at max_events would keep the matches
    # farthest in the future and drop today's. Fetch the horizon in date windows, nearest days
    # first, stop once enough matches were collected, then sort by kickoff and keep the nearest.
    collected, seen_ids = [], set()
    window_start = today
    while window_start <= end and len(collected) < max_events:
        window_end = min(window_start + timedelta(days=UPCOMING_WINDOW_DAYS - 1), end)
        batch = client.paginated("events/", {
            "status": "upcoming",
            "date_from": window_start.isoformat(),
            "date_to": window_end.isoformat(),
        })
        for event in batch:
            key = str(event.get("id") or event.get("event_id") or "")
            if key and key in seen_ids:
                continue
            seen_ids.add(key)
            collected.append(event)
        window_start = window_end + timedelta(days=1)
    far_future = datetime.max.replace(tzinfo=timezone.utc)
    collected.sort(key=lambda e: parse_kickoff(e) or far_future)
    truncated = len(collected) > max_events or window_start <= end
    events_total = len(collected)
    events = collected[:max_events]

    # Keep fixtures that kicked off a few hours ago (they leave the API's upcoming list at kickoff)
    # so they stay searchable in the app until their result and odds reach the dated archive.
    carried_ids = set()
    previous_snapshot = read_gzip_json(out / "events.json.gz")
    if isinstance(previous_snapshot, list):
        current_ids = {str(e.get("id") or e.get("event_id")) for e in events}
        for old_event in previous_snapshot:
            if not isinstance(old_event, dict):
                continue
            old_id = str(old_event.get("id") or old_event.get("event_id") or "")
            kickoff = parse_kickoff(old_event)
            if (old_id and old_id not in current_ids and kickoff is not None
                    and now - timedelta(hours=UPCOMING_CARRY_HOURS) <= kickoff <= now):
                events.append(old_event)
                carried_ids.add(old_id)
    atomic_gzip_json(out / "events.json.gz", events)
    state["upcoming_listed_at"] = now.isoformat()
    completed, skipped, failures = 0, 0, []
    budget_stopped = 0
    refreshed_event_ids, skipped_event_ids = [], []
    for event in events:
        event_id = event.get("id") or event.get("event_id")
        if event_id is None:
            continue
        event_key = str(event_id)
        if event_key in carried_ids:
            continue
        odds_path = out / "odds" / f"{event_id}.json.gz"
        event_date = str(get_value(event, "event_date", "date", "kickoff_at") or "")[:10]
        # Opening prices do not change. Fetch when the file is missing; for today's fixtures
        # refresh at most every `every_hours` hours (markets can appear late).
        if odds_path.exists():
            if event_date != today.isoformat():
                skipped += 1
                skipped_event_ids.append(event_key)
                continue
            last = hours_since(state["upcoming_odds_refreshed"].get(event_key), now)
            if last is not None and last < today_refresh_hours:
                skipped += 1
                skipped_event_ids.append(event_key)
                continue
        if request_limit is not None and client.request_count >= request_limit:
            budget_stopped += 1
            continue
        try:
            # The per-event summary exposes only a small fixed set. The odds
            # feed returns every consensus market/selection available for the match.
            rows = client.paginated("odds/", {
                "event_id": event_id,
                "bookmaker_slug": "consensus",
                "is_live": "false",
            })
            atomic_gzip_json(odds_path, rows)
            state["upcoming_odds_refreshed"][event_key] = now.isoformat()
            completed += 1
            refreshed_event_ids.append(event_key)
        except Exception as exc:
            failures.append({"event_id": event_id, "error": str(exc)})
            print(f"Upcoming odds collection failed for {event_id}: {exc}", file=sys.stderr)
    manifest = {
        "date_from": today.isoformat(), "date_to": end.isoformat(),
        "events_total_from_api": events_total,
        "events_archived": len(events),
        "events_truncated_by_cap": truncated,
        "max_events_cap": max_events,
        "odds_archived": completed,
        "odds_skipped_existing": skipped,
        "odds_deferred_by_budget": budget_stopped,
        "carried_from_previous_snapshot": len(carried_ids),
        "odds_refreshed_event_ids": refreshed_event_ids,
        "odds_skipped_existing_event_ids": skipped_event_ids,
        "failures": failures, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    upcoming_manifest = out / "manifest.json.gz"
    if CHANGES["data"] > changes_before or not upcoming_manifest.exists():
        atomic_gzip_json(upcoming_manifest, manifest, track=False)
    print(json.dumps({"upcoming_events": len(events), "upcoming_odds_refreshed": completed,
                      "upcoming_odds_skipped": skipped,
                      "upcoming_failures": len(failures)}, ensure_ascii=False), flush=True)
    if failures:
        raise RuntimeError(f"{len(failures)} upcoming odds requests failed")
    return {"events": len(events), "odds_refreshed": completed,
            "odds_skipped": skipped, "failures": len(failures)}


if __name__ == "__main__":
    main()
