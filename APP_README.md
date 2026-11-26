# BSD Analytics — Historical Match Finder

Private football research application for comparing all available BSD consensus odds markets against archived historical closing prices.

## Current workflow

1. Enter the home and away team names.
2. Find the fixture in the upcoming or historical archive.
3. Load every consensus market selection archived for that fixture.
4. Compare each selection with the same market, outcome, period and line in historical matches.
5. Rank historical matches by an overall odds-similarity percentage.

## Similarity calculation

Each current market selection is matched to the identical historical selection (market + period + line + outcome + push rule). A matched selection receives:

`100 × (1 − |current price − historical closing price| / max(current price, historical closing price))`

The match score is the arithmetic mean across **all selections available for the selected fixture**. A missing historical selection contributes zero, so a match with broad market coverage ranks above a match that happens to match only a few odds. Results are sorted by similarity, then by number of matched selections.

This is a descriptive price-distance score, not a probability that the same result will occur and not a betting recommendation.

## Market coverage and limitations

The application uses all consensus market rows exposed by the BSD odds feed for the selected fixture. Availability varies by match and competition. BSD currently prices match result, total goals, BTTS, double chance, draw no bet, Asian handicap, total corners, clean sheet and win-to-nil, including supported half-time/second-half variants. Markets that BSD does not price (for example cards, correct score, goalscorers and some combination/team-total markets) cannot be compared.

The free BSD plan returns consensus prices, not bookmaker-specific odds. Historical comparisons use `closing_decimal_odds`; upcoming fixture comparisons use the archived pre-match `decimal_odds`. The application does not reconstruct historical live price movements.

## Run locally

Python 3.11+:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-app.txt
export BSD_API_KEY="your-token"
export BSD_APP_PASSWORD="choose-a-long-unique-password"
export BSD_SESSION_SECRET="$(python -c "import secrets; print(secrets.token_urlsafe(48))")"
export BSD_ARCHIVE_DIR="data/football"
python app.py
```

Open http://127.0.0.1:8000.

## Security and deployment

- Keep the repository private.
- Never put `BSD_API_KEY` in frontend code, committed files, or public build variables.
- The Streamlit app reads the local archive; it does not call BSD during searches.
- Configure `BSD_APP_PASSWORD` in Streamlit Secrets.
- Use HTTPS and a production server for any public-facing deployment.

## Archive layout

Historical chunks: `data/football/<range>/events.json.gz` and `odds/<event_id>.json.gz`.

Upcoming snapshot: `data/football/upcoming/events.json.gz` and `odds/<event_id>.json.gz`.

The archive workflow now fetches the complete available consensus odds feed for each upcoming fixture, rather than only the small fixed event-odds summary.
