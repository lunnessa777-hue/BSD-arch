# BSD Analytics — Streamlit deployment

The Streamlit entry point is `streamlit_app.py`. The existing Flask prototype remains available as `python app.py`.

## Deploy on Streamlit Community Cloud

1. Keep this GitHub repository private.
2. In Streamlit Community Cloud, choose **Create app**.
3. Select repository `lunnessa777-hue/BSD-arch`, branch `main`, and main file path `streamlit_app.py`.
4. If the private repository is not listed, authorize Streamlit Community Cloud to access this private GitHub repository in the GitHub app installation settings.
5. In the app's **Settings → Secrets**, add the values below. Do not commit real secrets to GitHub.

```toml
BSD_APP_PASSWORD = "choose-a-long-unique-password"
BSD_ARCHIVE_DIR = "data/football"
```

6. Save and deploy. Streamlit installs dependencies from the root `requirements.txt`.

## Local run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export BSD_APP_PASSWORD="choose-a-long-unique-password"
streamlit run streamlit_app.py
```

PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:BSD_APP_PASSWORD="choose-a-long-unique-password"
streamlit run streamlit_app.py
```

## Current Streamlit scope

- Password gate for the app UI.
- Upcoming fixture search through BSD API.
- Current pre-match consensus 1X2 prices.
- Exact 1X2 matching against historical closing consensus prices.
- Local archive index rebuild.

This is the Streamlit port of the current 1X2 prototype, not the completed all-markets engine. The all-markets expansion remains a separate development task.

## Security and data

- Never commit BSD API credentials or the app password.
- Streamlit secrets are server-side; the browser UI does not display the API token.
- The password gate is a basic shared-password control, not a full identity provider. Use platform access controls and HTTPS for internet deployment.
- Keep the repository private and comply with the BSD API licence. Confirm that your Streamlit deployment's data handling and visibility remain within the licence terms.
- The app reads archive files present in the deployed repository. Streamlit Community Cloud syncs commits from the connected GitHub repository; if a new archive snapshot is not reflected, reboot the app from its management page. BSD_API_KEY remains only as a GitHub Actions repository secret for scheduled collection, not as a Streamlit secret.
