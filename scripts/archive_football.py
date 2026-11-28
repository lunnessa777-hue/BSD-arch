#!/usr/bin/env python3
"""Archive BSD Football API v2 events and consensus odds as gzip JSON."""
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


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--start-date", required=True, help="YYYY-MM-DD (UTC date)")
    p.add_argument("--end-date", required=True, help="YYYY-MM-DD (UTC date, inclusive)")
    p.add_argument("--max-events", type=int, default=10,
                   help="Safety cap for events processed in each date chunk (default: 1000)")
    p.add_argument("--output-dir", default="data/football")
    p.add_argument("--chunk-days", type=int, default=3, help="Initial chunk size; oversized chunks are split automatically")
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


def atomic_gzip_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(temp, "wt", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    temp.replace(path)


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

    def paginated(self, path: str, params: dict):
        results = []
        offset = 0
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


def archive_range(client: BSDClient, start: date, end: date, max_events: int, root: Path):
    day_dir = root / f"{start.isoformat()}_{end.isoformat()}"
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
        left = archive_range(client, start, midpoint, max_events, root)
        right = archive_range(client, midpoint + timedelta(days=1), end, max_events, root)
        return {
            "date_from": start.isoformat(),
            "date_to": end.isoformat(),
            "events_total_from_api": total_events,
            "split": True,
            "children": [left, right],
        }

    # The list endpoint is a fixture index. Scores (especially half-time)
    # are documented on the per-event detail endpoint, so enrich each archived
    # event before writing it. Rerunning a date range also backfills old archives.
    events = []
    detail_failures = []
    for summary in all_events:
        event_id = summary.get("id") or summary.get("event_id")
        if event_id is None:
            events.append(summary)
            detail_failures.append({"event": summary, "error": "Event has no id"})
            continue
        try:
            detail = client.get(f"events/{event_id}/")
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
    completed, skipped, failures = [], [], []
    for event in events:
        event_id = event.get("id")
        if event_id is None:
            failures.append({"event": event, "error": "Event has no id"})
            continue
        odds_path = day_dir / "odds" / f"{event_id}.json.gz"
        # Keep yesterday's archived odds fixed, but refresh today's odds
        # on every scheduled run so newly available closing prices are captured.
        event_date = str(get_value(event, "event_date", "date", "kickoff_at") or "")
        is_current_archive_day = event_date[:10] == end.isoformat()
        if odds_path.exists() and not is_current_archive_day:
            skipped.append(str(event_id))
            continue
        # Reuse odds from an earlier unsplit archive with the same date range.
        legacy_path = root / f"{args_start}_{args_end}" / "odds" / f"{event_id}.json.gz"
        if legacy_path.exists() and legacy_path != odds_path:
            odds_path.parent.mkdir(parents=True, exist_ok=True)
            import shutil
            shutil.copy2(legacy_path, odds_path)
            skipped.append(str(event_id))
            continue
        try:
            odds = client.paginated("odds/", {"event_id": event_id})
            atomic_gzip_json(odds_path, odds)
            completed.append(str(event_id))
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
        "failures": failures,
        "event_detail_failures": detail_failures,
        "event_details_fetched": len(events) - len(detail_failures),
        "api_requests": client.request_count,
        "odds_scope": "Free-plan consensus odds; not bookmaker-level tick history",
    }
    atomic_gzip_json(day_dir / "manifest.json.gz", manifest)
    result = {
        "date_from": start.isoformat(),
        "date_to": end.isoformat(),
        "events_total_from_api": total_events,
        "events_archived": len(events),
        "odds_completed": len(completed),
        "odds_skipped": len(skipped),
        "failures": len(failures) + len(detail_failures),
        "event_details_fetched": len(events) - len(detail_failures),
        "event_detail_failures": len(detail_failures),
        "output": str(day_dir),
    }
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return result


def main():
    global args_start, args_end
    args = parse_args()
    start, end = valid_date(args.start_date), valid_date(args.end_date)
    if end < start:
        raise SystemExit("--end-date must be on or after --start-date")
    if args.max_events < 1 or args.max_events > 1000:
        raise SystemExit("--max-events must be between 1 and 1000")
    if args.chunk_days < 1 or args.chunk_days > 31:
        raise SystemExit("--chunk-days must be between 1 and 31")

    token = os.environ.get("BSD_API_KEY", "").strip()
    if not token:
        raise SystemExit("Missing BSD_API_KEY environment variable (configure it as a GitHub Actions secret).")

    args_start, args_end = start.isoformat(), end.isoformat()
    client = BSDClient(token)
    root = Path(args.output_dir)
    leagues_error = None
    leagues_count = None
    try:
        leagues_count = archive_leagues(client, root)
    except Exception as exc:
        # Keep the last known league catalogue; fixture/odds collection can continue.
        leagues_error = str(exc)
        print(f"League catalogue refresh failed; retaining previous snapshot: {exc}", file=sys.stderr)
    chunks = []
    cursor = start
    while cursor <= end:
        chunk_end = min(cursor + timedelta(days=args.chunk_days - 1), end)
        chunks.append(archive_range(client, cursor, chunk_end, args.max_events, root))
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
        "leagues_snapshot_updated": leagues_error is None,
        "leagues_count": leagues_count,
        "leagues_error": leagues_error,
        "chunks": chunks,
    }
    summary_dir = root / f"{args_start}_{args_end}"
    upcoming_error = None
    try:
        archive_upcoming(client, root)
    except Exception as exc:
        upcoming_error = exc
        print(f"Upcoming snapshot collection failed: {exc}", file=sys.stderr)

    # Record the complete run count, including the upcoming-fixture refresh.
    summary["api_requests"] = client.request_count
    summary["upcoming_snapshot_updated"] = upcoming_error is None
    if upcoming_error:
        summary["upcoming_error"] = str(upcoming_error)
    atomic_gzip_json(summary_dir / "run_manifest.json.gz", summary)
    print(json.dumps({
        "events_total_from_api": summary["events_total_from_api"],
        "events_archived": summary["events_archived"],
        "failures": failures,
        "api_requests": client.request_count,
        "chunks": totals["leaf_chunks"],
        "upcoming_snapshot_updated": upcoming_error is None,
        "summary": str(summary_dir / "run_manifest.json.gz"),
    }, ensure_ascii=False))

    if failures:
        raise SystemExit(1)
    if upcoming_error:
        raise SystemExit(1)


    deduplicate_archive(root)



def _event_score_rank(event: dict):
    """Rank snapshots so scored results beat unplayed fixtures."""
    score_keys = ("home_score", "away_score", "half_time_home_score", "half_time_away_score")
    score_count = sum(event.get(key) not in (None, "") for key in score_keys)
    status = str(event.get("status") or "").strip().lower()
    completed = status in {"finished", "complete", "completed", "ended", "ft", "full_time"}
    return score_count, int(completed)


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


def archive_upcoming(client: BSDClient, root: Path, horizon_days: int = 45, max_events: int = 500):
    """Persist upcoming fixtures and their current consensus odds for app-side lookup."""
    today = datetime.now(timezone.utc).date()
    end = today + timedelta(days=horizon_days)
    events = client.paginated("events/", {
        "status": "upcoming",
        "date_from": today.isoformat(),
        "date_to": end.isoformat(),
    })
    events_total = len(events)
    events = events[:max_events]
    out = root / "upcoming"
    atomic_gzip_json(out / "events.json.gz", events)
    completed, skipped, failures = 0, 0, []
    refreshed_event_ids, skipped_event_ids = [], []
    for event in events:
        event_id = event.get("id") or event.get("event_id")
        if event_id is None:
            continue
        odds_path = out / "odds" / f"{event_id}.json.gz"
        event_date = str(get_value(event, "event_date", "date", "kickoff_at") or "")[:10]
        # Cache future fixtures' consensus odds. Refresh only missing files and
        # fixtures scheduled for today; this avoids hundreds of repeat API calls
        # on every five-hour archive run while keeping match-day prices current.
        if odds_path.exists() and event_date != today.isoformat():
            skipped += 1
            skipped_event_ids.append(str(event_id))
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
            completed += 1
            refreshed_event_ids.append(str(event_id))
        except Exception as exc:
            failures.append({"event_id": event_id, "error": str(exc)})
            print(f"Upcoming odds collection failed for {event_id}: {exc}", file=sys.stderr)
    manifest = {
        "date_from": today.isoformat(), "date_to": end.isoformat(),
        "events_total_from_api": events_total,
        "events_archived": len(events),
        "events_truncated_by_cap": events_total > len(events),
        "max_events_cap": max_events,
        "odds_archived": completed,
        "odds_skipped_existing": skipped,
        "odds_refreshed_event_ids": refreshed_event_ids,
        "odds_skipped_existing_event_ids": skipped_event_ids,
        "failures": failures, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    atomic_gzip_json(out / "manifest.json.gz", manifest)
    print(json.dumps({"upcoming_events": len(events), "upcoming_odds_refreshed": completed,
                      "upcoming_odds_skipped": skipped,
                      "upcoming_failures": len(failures)}, ensure_ascii=False), flush=True)
    if failures:
        raise RuntimeError(f"{len(failures)} upcoming odds requests failed")
    return {"events": len(events), "odds_refreshed": completed,
            "odds_skipped": skipped, "failures": len(failures)}

if __name__ == "__main__":
    main()
