# BSD Analytics — Historical Match Finder

Private web application prototype for exact consensus 1X2 historical match searches.

## Current flow

1. Enter home and away team names.
2. Search upcoming BSD fixtures and preserve home/away order.
3. Select the intended fixture when more than one result is returned.
4. Fetch its current pre-match consensus 1X2 prices.
5. Search the private archive for an exact match against all three historical **closing consensus** prices.

The historical index deliberately does not mix opening, last-observed, and closing prices. Historical rows without all three closing prices are excluded rather than guessed.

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

PowerShell:

```powershell
$env:BSD_API_KEY="your-token"
$env:BSD_APP_PASSWORD="choose-a-long-unique-password"
$env:BSD_SESSION_SECRET=(python -c "import secrets; print(secrets.token_urlsafe(48))")
$env:BSD_ARCHIVE_DIR="data/football"
python app.py
```

## Routes

- `GET /api/fixtures?home=...&away=...`
- `GET /api/fixture/{event_id}/odds`
- `GET /api/historical-matches?home=...&draw=...&away=...`
- `POST /api/rebuild-index`
- `GET /api/health`
- `GET/POST /login` and `POST /logout`

## Security and deployment

- Keep the repository private.
- Never put `BSD_API_KEY` in frontend code, committed files, or public build variables.
- The backend reads the archive locally; the browser never receives the API key or raw archive.
- The dashboard and API routes require a successful password login. Configure `BSD_APP_PASSWORD` and a long random `BSD_SESSION_SECRET`; if either is missing, the app fails closed.
- Sessions are signed, HTTP-only, SameSite=Lax cookies with an eight-hour lifetime. Set `BSD_COOKIE_SECURE=1` when running behind HTTPS.
- This is a basic single-password gate, not a full identity provider or a substitute for HTTPS, a production WSGI server, and network-level access controls.
- Use a production WSGI server and HTTPS for deployment; do not expose Flask's development server.

## Data caveats

- BSD consensus prices are aggregate prices, not bookmaker-specific prices.
- Exact comparison normalizes decimal odds to two decimal places.
- Current fixture prices use the current pre-match consensus `decimal_odds`; historical prices use `closing_decimal_odds`.
- This is not tick-history reconstruction. A missing closing price is not fabricated.
- Expected archive layout: `data/football/<range>/<chunk>/events.json.gz` and `odds/<event_id>.json.gz`.
