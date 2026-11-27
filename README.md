# BSD-arch

Private BSD Football API v2 archive and BSD Analytics Historical Match Finder prototype.

## Archive automation

The GitHub Actions workflow runs automatically every 5 hours at **00:00, 05:00, 10:00, 15:00, and 20:00 UTC** (03:00, 08:00, 13:00, 18:00, and 23:00 in Türkiye, UTC+3).

Each scheduled run archives fixtures for **yesterday and today in the Europe/Istanbul calendar**. Today's odds are refreshed on each run; yesterday's existing odds files are retained rather than re-fetched. The Streamlit archive viewer reads the committed GitHub archive and does not call the BSD API. BSD API requests are made by the GitHub Actions collector only.

Manual runs are also available under **Actions → BSD football archive → Run workflow**.

Manual inputs:
- Start and end dates (`YYYY-MM-DD`, inclusive; workflow input dates are passed directly to the collector).
- `max_events` per chunk (default 1000; maximum 1000).
- `chunk_days` initial chunk size (default 3); oversized chunks split automatically.

Configure `BSD_API_KEY` under **Settings → Secrets and variables → Actions**. Never put the key in source files, workflow inputs, commits, frontend code, or chat.

The collector writes compressed event and odds responses plus per-chunk manifests and a run manifest, including the API request count. Partial results are committed when collection fails, and the workflow is then marked failed for investigation.

## BSD Analytics app

The repository includes a first web-app prototype for **Historical Match Finder**:
- Enter home and away team names.
- Find the upcoming fixture automatically through BSD.
- Fetch current pre-match consensus 1X2 prices.
- Search archived matches for an exact match against all three historical closing consensus prices.

See [APP_README.md](APP_README.md) for local setup and routes. The app uses Flask and reads the archive from disk. It must run on a trusted backend; the BSD API key is never sent to the browser. The prototype has no user authentication yet, so do not expose it publicly before adding access control.

## Archive layout

The collector stores data under:

`data/football/<requested-range>/<chunk-range>/events.json.gz`

with per-event odds files in:

`data/football/<requested-range>/<chunk-range>/odds/<event_id>.json.gz`

and manifests alongside them.

## API and quota notes

- API base: `https://sports.bzzoiro.com/api/v2/`
- Authentication: `Authorization: Token …`
- Pagination uses `limit` / `offset`, maximum page size 200.
- Free-plan odds are consensus prices, not bookmaker-specific prices.
- This is not a guaranteed complete odds tick-history archive. The app's historical exact matcher uses closing consensus prices only where all three 1X2 closing values are present.

## Data handling

Keep this repository private. BSD's API licence permits internal historical archiving for research/backtesting subject to its terms, but does not permit redistributing raw API data as a standalone dataset/feed/API. Review the current [BSD API licence](https://sports.bzzoiro.com/docs/api-license/) and plan limits before use.
