# Optional browser demo

The exercise does not require a frontend. This thin UI is an optional demo of the existing authenticated REST API; the CLI, Swagger and database design remain the primary deliverables.

## Install this update

Extract the files in this archive into the existing project directory (the directory that contains `.env`, `Dockerfile`, `app`, and `scripts`). Allow replacing `app/main.py`. It includes the previously applied Swagger bearer authentication fix and the new homepage/static asset routes. Other API logic, migrations, and credentials are not replaced. Do not regenerate credentials or replay with `--clean` just to install the UI.

No new dependencies are required. Docker already copies the entire `app` directory, including `app/web`.

Test locally:
```powershell
python -m uvicorn app.main:create_app --factory --port 8000 --no-access-log
```
In the browser open http://127.0.0.1:8000/. If a development server is still running, stop it first. Check http://127.0.0.1:8000/docs for the Swagger Authorize button.

Run the two new, database-free UI route tests (install requirements-dev.txt first if necessary):
```powershell
python -m pytest -v tests/test_web.py
```

Commit and deploy:
```powershell
git add app/main.py app/web tests/test_web.py FRONTEND_GUIDE.md
git commit -m "Add guided procurement pilot demo"
git push origin main
```

After Render reports Live, open https://synq-fde-pilot-ci9f.onrender.com/ and hard refresh (Ctrl+F5). Re-run the real hosted checks:
```powershell
$base = "https://synq-fde-pilot-ci9f.onrender.com"
python -m scripts.smoke_check --url $base
python -m scripts.deployment_check --url $base
```

## Review the live demo

1. Select a sample case. It fills the sample name and suggests the appropriate credential, not a server-side identity.
2. Paste the matching temporary reader token, privately provided by the pilot operator. Paste only the token, not the word Bearer. The browser never receives tokens automatically and this UI does not persist them or put them in URLs. The server chooses the authenticated tenant and role from the token. A wrong reader token may show results for its own authorized scope, so make sure the token matches the selected example.
3. Click Find payment terms. The outcome and source citations are from POST /answers. Sample cards are clearly labeled expected outcomes for the seeded fixtures. Expand View raw API response if desired.
4. Try Alder Operations / Kite Bearings (30), Alder Finance / Kite Bearings (conflict), Birch Operations / Kite Bearings (90), Alder Operations / Finch Metals (insufficient), Alder Finance / Wren Plastics (75). Switch to the appropriate token when changing credential.
5. Optional: use Feed playground with a privately provided feed token. Load and send steps 1–7 in order on the same generated document and company. The steps demonstrate applied, retry, duplicate_revision, stale, revision_conflict, withdrawal, and delayed stale updates. The browser generates unique demo IDs and shows the actual API response. The write occurs only when Send event is clicked. These synthetic records remain in the sandbox. Do not edit fixture IDs or use any production data. Load the demo supplier into the lookup and use the reader token for the same company after withdrawal; insufficient evidence is expected.
6. Clear tokens before showing a screen recording. Never commit `.env` or expose database connection strings. Use only temporary demo credentials shared privately.

The Swagger docs remain at /docs. The health and readiness endpoints, migration commands, and integration/concurrency tests are unchanged. If the browser UI is unavailable, use the original CLI commands in README.md.

## Verification of this update

Python and JavaScript syntax checks passed. FastAPI route/authorization/OpenAPI checks passed in the authoring environment with database calls mocked. JavaScript lookup and feed flows passed a simulated DOM / mock HTTP test. The local Chromium executable was unavailable, so full visual browser testing and live Render/Neon retesting of this update remain for the operator. These UI tests do not replace the previously executed real PostgreSQL concurrency and deployment checks.
