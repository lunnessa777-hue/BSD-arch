#!/usr/bin/env python3
"""Archive BSD Football API v2 events and consensus odds as gzip JSON."""
from __future__ import annotations

import argparse
import gzip
import json
import os
import sys
import time
from datetime import date, datetime, timezone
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
                   help="Safety cap for events processed in this run (default: 10)")
    p.add_argument("--output-dir", default="data/football")
    return p.parse_args()


def valid_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid date {value!r}; expected YYYY-MM-DD") from exc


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


def main():
    args = parse_args()
    start, end = valid_date(args.start_date), valid_date(args.end_date)
    if end < start:
        raise SystemExit("--end-date must be on or after --start-date")
    if args.max_events < 1 or args.max_events > 1000:
        raise SystemExit("--max-events must be between 1 and 1000")

    token = os.environ.get("BSD_API_KEY", "").strip()
    if not token:
        raise SystemExit("Missing BSD_API_KEY environment variable (configure it as a GitHub Actions secret).")

    client = BSDClient(token)
    root = Path(args.output_dir)
    day_dir = root / f"{start.isoformat()}_{end.isoformat()}"
    all_events = client.paginated("events/", {
        "date_from": start.isoformat(),
        "date_to": end.isoformat(),
    })
    total_events = len(all_events)
    events_truncated = total_events > args.max_events
    events = all_events[:args.max_events]

    atomic_gzip_json(day_dir / "events.json.gz", events)
    completed, skipped, failures = [], [], []
    for event in events:
        event_id = event.get("id")
        if event_id is None:
            failures.append({"event": event, "error": "Event has no id"})
            continue
        odds_path = day_dir / "odds" / f"{event_id}.json.gz"
        if odds_path.exists():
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
        "events_truncated_by_cap": events_truncated,
        "max_events_cap": args.max_events,
        "odds_completed_event_ids": completed,
        "odds_skipped_existing_event_ids": skipped,
        "failures": failures,
        "api_requests": client.request_count,
        "odds_scope": "Free-plan consensus odds; not bookmaker-level tick history",
    }
    atomic_gzip_json(day_dir / "manifest.json.gz", manifest)
    print(json.dumps({
        "events_total_from_api": total_events,
        "events_archived": len(events),
        "events_truncated_by_cap": events_truncated,
        "odds_completed": len(completed),
        "odds_skipped": len(skipped),
        "failures": len(failures),
        "api_requests": client.request_count,
        "output": str(day_dir),
    }, ensure_ascii=False))
    if failures or events_truncated:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
