# BSD-arch

Private archive of BSD Football API v2 event and odds responses for internal research and backtesting.

## Setup

1. In **Settings → Secrets and variables → Actions**, create a repository secret named `BSD_API_KEY`.
2. Never put the API key in source files, workflow inputs, commits, or chat.
3. Open **Actions → BSD football archive → Run workflow**.
4. Supply UTC start/end dates in `YYYY-MM-DD` format. The end date is inclusive.
5. The initial safety cap is **10 events per run**. Raise it deliberately after reviewing the first test run and your BSD quota.

The workflow is manual only; no schedule is enabled.

## Stored files

For each requested date range, the collector writes:

- `events.json.gz`: event records returned by the events endpoint.
- `odds/<event_id>.json.gz`: paginated odds records for each event.
- `manifest.json.gz`: retrieval timestamp, counts, failures, and request count.

Files are written atomically. Existing per-event odds files are skipped on reruns. A failed odds request is recorded in the manifest and causes the workflow to fail so it can be investigated and rerun.

## API and quota notes

- API base: `https://sports.bzzoiro.com/api/v2/`
- Authentication: `Authorization: Token …`
- Pagination uses `limit` and `offset`; page size is capped at 200.
- The collector observes HTTP 429 `Retry-After` responses and retries.
- The default run cap is intentionally small. Review your plan's current quota before expanding it.
- With a free BSD key, odds are consensus-level. This archive does **not** represent bookmaker-specific prices or a guaranteed tick-by-tick odds history.

## Data handling

Keep this repository private. BSD's API licence permits internal historical archiving for research/backtesting subject to its terms, but does not permit redistributing raw API data as a standalone dataset/feed/API. Review the current BSD API licence and plan limits before use.
