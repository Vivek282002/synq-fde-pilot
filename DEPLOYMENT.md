# Deployment checklist (Neon + container host)

**Deployment completed and verified on 18 December 2026.** Hosted API: https://synq-fde-pilot-ci9f.onrender.com (Render Docker service; Neon PostgreSQL 18.7). The commands below also serve as reproducible setup guidance for a fresh sandbox. Existing deployment evidence is in evidence/. Never paste connection strings or bearer tokens into an AI chat, source file, README, public form, or screenshot.

## 1. Create an empty Neon sandbox

1. Sign in at https://console.neon.tech/ and create a disposable project (choose a suitable region and plan).
2. On the connection dialog, select your sandbox database and disable pooling for the **direct** connection string. Copy it privately; keep the TLS settings Neon supplies (e.g. `sslmode=require`).
3. From the project folder run the Python environment and credential generator in the README if not done. Edit **.env** in your own editor: replace DATABASE_URL with the copied direct string. Set MIGRATION_DATABASE_URL to the same direct URL. Leave the six generated tokens intact.
4. Run:

```powershell
python -m scripts.migrate
python -m scripts.migrate
```

Expected on an empty database: first command applies two files; second applies none. On the existing deployed database both should be no-ops. Record actual output; don't screenshot .env.

**Connection choice:** direct both for app and migration runner. Low pilot traffic and short-lived connections make this easier to reason about. For higher concurrency switch app to a bounded pool (possibly Neon pooled endpoint), leaving migrations on direct. No persistent session state is required: locks are transaction-scoped, and auto-prepared statements are disabled. See Neon [pooling docs](https://neon.com/docs/connect/connection-pooling).

## 2. Rehearse migration separately

In the Neon console create another disposable database (e.g., `pilot_rehearsal`) or a branch with a genuinely empty database. Do not point the rehearsal at the main pilot database. Branches created from populated databases inherit data; create a new empty database there if necessary. Add its direct URL as REHEARSAL_DATABASE_URL in the private .env. See Neon [branching docs](https://neon.com/docs/introduction/branching).

```powershell
python -m scripts.rehearse | Tee-Object evidence/neon-migration-rehearsal.txt
```

A SQL-level rehearsal was completed on Neon branch migration-rehearsal and is documented in evidence/neon-migration-evidence.txt; do not rerun the fresh-database script against that populated rehearsal database. The script refuses a nonempty schema, applies v1, creates a synthetic event, checks the answer, applies additive v2, verifies the exact same answer and original event deduplication, and reruns migrations (no-op). Keep the disposable rehearsal database separate; delete it after review if desired.

The same rehearsal is possible with Docker locally: while .env still points to the generated local DB, create a second database and set REHEARSAL_DATABASE_URL in PowerShell:

```powershell
docker compose exec db createdb -U pilot pilot_rehearsal
$db = ((Get-Content .env | Where-Object { $_ -like 'DATABASE_URL=*' }) -replace '^DATABASE_URL=', '')
$env:REHEARSAL_DATABASE_URL = $db -replace '/pilot$', '/pilot_rehearsal'
python -m scripts.rehearse
Remove-Item Env:REHEARSAL_DATABASE_URL
```

## 3. Deploy the API on a container host

Render is one option; a different sandbox capable of running the Dockerfile is fine. Check account/plan availability and choose a plan you are comfortable with before proceeding. For a quick partial demonstration you can run the API locally against Neon, but this alone is not a hosted service.

- Create a **private** GitHub repository. In this folder, `git init`, `git add .`, `git status` (verify .env is absent), `git commit -m "Implement procurement evidence pilot"`, `git branch -M main`, add your private remote URL and push. Never put tokens in the remote URL; use your normal Git credential manager.
- On Render create a Web Service from that private repository, set language/runtime to Docker, select the branch, and use the root Dockerfile. It binds to 0.0.0.0 and honors PORT (default 8000).
- Set runtime environment variables using the provider's secret/environment settings: DATABASE_URL, and all six TOKEN_* variables from your private .env. Do not add .env to the repo or Docker image. Do not set POSTGRES_PASSWORD on the hosted API: its DB is Neon. The migration URL need not be supplied to the API host because migrations were deliberately executed separately.
- Set health check path to /ready. Deploy after the migrations above succeed. Save the assigned HTTPS base URL for the private submission. Do not grant public access to your private repo.
- If sharing access with reviewers, share **temporary synthetic reader/feed credentials only through a private channel**. They do not need your database password. Rotate or revoke demo credentials after the review.

Official host instructions: https://render.com/docs/docker and https://render.com/docs/web-services. The Dockerfile was successfully built by Render and the Uvicorn service started on port 10000; see the hosted verification evidence.

## 4. Verify cloud reads and capture evidence

PowerShell (current deployment is already seeded, so replay without --clean):

```powershell
$base = "https://synq-fde-pilot-ci9f.onrender.com"
Invoke-RestMethod "$base/ready"
python -m scripts.replay --url $base | Tee-Object evidence/neon-replay.txt
python -m scripts.smoke_check --url $base | Tee-Object evidence/neon-smoke.txt
python -m scripts.deployment_check --url $base | Tee-Object evidence/neon-deployment-check.txt
python -m scripts.replay --url $base
```

The deployment check creates a uniquely named synthetic document via API, independently connects to the configured database URL and verifies the committed event and current revision, then reads the exact citation through the API. It requires a Neon-style hostname unless --allow-local is passed. This cross-check plus your actual Neon and service dashboard screenshots proves the hosted API reads/writes the intended database. It prints no DB URL, password, bearer token, or restricted content. The synthetic marker can remain in the disposable database for review.

If you prefer a local API using the cloud DB before deploying, use `python -m uvicorn app.main:create_app --factory --port 8000 --no-access-log` in one terminal and run the scripts against http://127.0.0.1:8000 in another. Clearly label such evidence as local API + Neon, not hosted API.

## 5. Collect and submit

- Source archive or private repository invitation (confirm reviewer access with Synq).
- Hosted URL (if working), redacted service dashboard and Neon database screenshots, actual command evidence.
- Test output, local and Neon migration rehearsal output, and actual cloud API evidence; see the README evidence list.
- Operations note and your own AI-disclosure video.
- If hosting blocks you, state exactly what is blocked and include the reproducible local fallback and evidence. Do not claim a deployment that you did not complete.

Verify the submission archive contains no .env, secrets, cache, virtual environment, database dumps or unrelated data.
