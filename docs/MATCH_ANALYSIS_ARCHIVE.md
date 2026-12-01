# BSD match-analysis archive

This collector is separate from the historical odds/results archive.

## Safety and scope

- Uses only free BSD Football API v2 endpoints.
- The workflow is manual-dispatch only: no schedule and no push trigger.
- Reads match IDs and team IDs from the existing local archive; it does not search the live API for fixtures.
- Checks the match availability endpoint before requesting sub-resources.
- Stops at the per-run request cap and when BSD's RateLimit remaining value reaches the 1,000-request reserve.
- Does not call the paid per-bookmaker comparison endpoint.
- Writes only below data/football/analysis; it does not alter events, historical odds, or existing model code.

## Stored data

- matches/{event_id}.json.gz: match metadata, availability, stats, lineups, predictions, incidents and latest consensus odds.
- odds_history/{event_id}/{timestamp}.json.gz: timestamped consensus odds snapshots.
- teams/{team_id}.json.gz: rolling team form and current squad availability.
- collection_state.json.gz: last run summary and collection errors.

Snapshots begin when the collector is first run. It cannot reconstruct old lineups or historical odds movement that BSD did not retain. Missing fields remain missing and are never converted to zero.

## Run it

Open GitHub Actions → BSD match analysis archive (manual, free-plan safe) → Run workflow.

Defaults: at most 40 matches, at most 400 requests, and a 1,000-request BSD quota reserve. A run can stop earlier if the BSD response headers show less remaining quota. CI syntax checks do not call BSD.
