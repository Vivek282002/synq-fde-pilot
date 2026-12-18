# Procurement Evidence Pilot

A small FastAPI + PostgreSQL service for current supplier payment terms with exact, authorized citations. It uses the supplied synthetic Alder/Birch event feed, versioned SQL migrations, and a deterministic evidence extractor. The optional browser interface makes the existing REST API easy to demonstrate; no LLM or vector database is required.

## Live demo

- **Guided homepage:** [https://synq-fde-pilot-ci9f.onrender.com/](https://synq-fde-pilot-ci9f.onrender.com/)
- **API documentation:** [https://synq-fde-pilot-ci9f.onrender.com/docs](https://synq-fde-pilot-ci9f.onrender.com/docs)
- **Readiness:** [https://synq-fde-pilot-ci9f.onrender.com/ready](https://synq-fde-pilot-ci9f.onrender.com/ready)

The service uses Render and Neon PostgreSQL (Singapore). It may take a moment to start after being idle. The supplied fixtures were replayed through the authenticated API; the hosted sandbox is already seeded.

### How to use the browser demo

1. Select a sample or enter a supplier name. The selected identity indicates which token to use; it does not grant access.
2. Paste the corresponding temporary reader token, provided privately. Paste **only the token**, not the word `Bearer`. The page does not embed or persist credentials. The API derives the actual company and role from the token.
3. Click **Find payment terms** and inspect the returned status, exact document ID, revision and quoted line. Expand **View raw API response** to see the JSON.
4. Optionally use **Feed playground** with the corresponding feed token. Its seven steps demonstrate applied, retry, duplicate revision, stale update, conflict, withdrawal and delayed stale update. Use the generated unique demo document; do not alter the supplied fixture IDs. These are real writes to the sandbox, not simulated results.
5. For technical testing, open Swagger at `/docs`, click **Authorize**, and paste only the token. Swagger adds the `Bearer` prefix automatically.

See [FRONTEND_GUIDE.md](FRONTEND_GUIDE.md) for the optional interface and setup instructions.

### Expected payment-term scenarios after fixture replay

| Reader identity | Supplier | Expected outcome |
| --- | --- | --- |
| Alder Operations | Kite Bearings | 30 days; terms-02 revision 1 |
| Alder Finance | Kite Bearings | Conflicting evidence: 30 and 45 days; no chosen value |
| Birch Operations | Kite Bearings | 90 days; terms-01 revision 1 |
| Birch Finance | Kite Bearings | 90 days; terms-01 revision 1 |
| Alder Operations | Finch Metals | Insufficient evidence (withdrawn) |
| Alder Finance | Cedar Components | Insufficient evidence (no supporting line) |
| Alder Operations | Wren Plastics | Insufficient evidence (Finance-only) |
| Alder Finance | Wren Plastics | 75 days; terms-05 revision 2 |
| Birch Finance | Wren Plastics | Insufficient evidence (different company) |

### Temporary demo access

The six credential names are `TOKEN_ALDER_OPERATIONS`, `TOKEN_ALDER_FINANCE`, `TOKEN_BIRCH_OPERATIONS`, `TOKEN_BIRCH_FINANCE`, `TOKEN_ALDER_FEED`, and `TOKEN_BIRCH_FEED`. Values are generated locally and configured on the hosting service as environment secrets. Share only temporary API tokens through a private, access-restricted channel. Do not distribute the full `.env`, database connection URI, or passwords; rotate the tokens after review. Do not expose credentials in recordings or logs.

## Quick start — Windows PowerShell (Docker Desktop running)

Prerequisites: Python 3.12, Docker Desktop (for local fallback), and a terminal opened in the repository. Use a fresh checkout and a disposable local database; do not overwrite an existing Neon-configured `.env`. This creates local credentials, not the tokens of the already-deployed service.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.generate_credentials
docker compose up -d db
docker compose run --rm app python -m scripts.migrate
docker compose up -d app
```

If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` in place of `python` for all commands, or activate with an appropriate local execution policy. On Linux/macOS: use `python3.12 -m venv .venv` then `source .venv/bin/activate`.

Wait until the service is ready:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/ready
python -m scripts.replay --clean
python -m scripts.smoke_check
python -m scripts.deployment_check --allow-local
python -m scripts.query alder_operations "Kite Bearings"
python -m scripts.query alder_finance "Kite Bearings"
python -m scripts.query birch_operations "Kite Bearings"
python -m scripts.replay
```

The `--clean` assertion requires a new DB; repeat without it. The last fixture returns an intentional HTTP 409 every time. The second replay returns retry for all previously accepted events. The deployment check adds a unique, synthetic marker to the sandbox. Local homepage: http://127.0.0.1:8000/. Swagger UI: http://127.0.0.1:8000/docs (click Authorize and paste the token alone; raw HTTP clients use the full `Authorization: Bearer <token>` header).

Alternative if PostgreSQL is installed without Docker: create a disposable database, set the correct local `DATABASE_URL` and, if set, `MIGRATION_DATABASE_URL` in `.env`, run `python -m scripts.migrate`, then `python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log`. Keep the database running. No Docker needed for local Python execution.

Stop local containers without deleting records: `docker compose down`. **Do not run** `docker compose down -v` on a database that holds data you need.

## Integration tests (real PostgreSQL)

Use a dedicated disposable PostgreSQL database (local or a separate Neon branch), not the hosted submission database. For the local Docker fallback, from PowerShell:

```powershell
docker compose exec db createdb -U pilot pilot_tests
$db = ((Get-Content .env | Where-Object { $_ -like 'DATABASE_URL=*' }) -replace '^DATABASE_URL=', '')
$env:TEST_DATABASE_URL = $db -replace '/pilot$', '/pilot_tests'
python -m pytest -q -s
```

These commands assume the generated local URL has not yet been replaced with a cloud URL. If you already changed it, set TEST_DATABASE_URL privately to the correct local test database URL instead. The database only needs to be created once. On other operating systems set TEST_DATABASE_URL in your shell or .env without exposing it. Each test creates its own random PostgreSQL schema, runs migrations, and drops only that schema on exit. Use a direct connection with permission to create schemas. The database-dependent integration tests intentionally fail when `TEST_DATABASE_URL` is absent; they never silently use a mock or the application database. The two optional homepage/OpenAPI tests do not need a database. If you use a Neon test branch, privately configure its direct connection URI as `TEST_DATABASE_URL`; do not change the hosted app's database.

Concurrency test starts simultaneous HTTP requests using a thread barrier; each request opens a separate real DB connection. It checks highest revision, exact retry, duplicate revisions, same-revision conflicts and same-ID/different-content conflicts; separate event tests exercise stale-history conflicts and withdrawal. The test prints actual statuses and winner. The failure-injection test uses a DB trigger to raise an exception on the last write, then verifies all three tables are unchanged before successfully retrying.

The full updated suite contains 10 database/integration tests and 2 homepage/OpenAPI route tests. Run the UI checks separately if desired:

```powershell
python -m pytest -v tests/test_web.py
```

The original 10 integration tests passed on real PostgreSQL 16.2; the latest 12-test total is the expected count, not a claim of a new full regression run. Capture any final run with:

```powershell
python -m pytest -v -s | Tee-Object -FilePath evidence/personal-tests.txt
```

## HTTP API

| Endpoint | Identity | Result |
| --- | --- | --- |
| GET / | None | Optional guided browser interface |
| GET /docs | None | Interactive OpenAPI documentation |
| GET /health | None | Process is running |
| GET /ready | None | Database and required schema are readable; 503 if unavailable |
| POST /events | Feed only | 200 applied/stale/retry/duplicate_revision; 409 conflict |
| POST /answers | Operations or Finance reader | 200 answered/insufficient_evidence/conflicting_evidence |

Protected endpoints require `Authorization: Bearer <generated-token>`. Missing/invalid credential: 401; valid wrong role: 403; malformed or unsupported input: 422. Unknown fields rejected. Validation error responses intentionally do not echo request bodies. Database failures return 503 without exposing SQL or excerpts. Revision is a strict positive signed 64-bit integer.

Example event body:

```json
{"event_id":"new-event","document_id":"new-doc","revision":1,"operation":"upsert","supplier":"Example Supplier","visibility":"operations","excerpt":"Payment terms: net 30 days."}
```

Withdrawals omit supplier, visibility and excerpt:

```json
{"event_id":"withdraw-1","document_id":"new-doc","revision":2,"operation":"withdraw"}
```

Ask:

```json
{"supplier":"Kite Bearings","question":"What are the payment terms?"}
```

Expected Alder Operations response after replay:

```json
{
  "status": "answered",
  "net_days": 30,
  "citations": [
    {"document_id": "terms-02", "revision": 1, "line": "Payment terms: net 30 days."}
  ]
}
```

Conflicting evidence contains citations but no net_days. No supporting evidence returns {"status":"insufficient_evidence","citations":[]}, whether supplier is absent, withdrawn, or restricted. Exact supporting line uses the field `line`. The literal question and supplier are compared case-insensitively after trimming. Terms must occupy an entire line and match the prescribed syntax. Leading zero positive numbers normalize to the same value.

### API flow

```
Bearer token -> server-side identity (company + role)
    POST /events -> strict schema -> per-company locked transaction
       -> feed_events + document_revisions + current_documents
    POST /answers -> current revision join -> company + role + supplier filter
       -> extract exact supporting lines -> agreed/conflicting/insufficient
```

`companies` provides stable lock rows; `feed_events` records accepted event IDs and their full payloads; `document_revisions` preserves revision business fields (even stale/withdrawn); `current_documents` points to the latest revision. Every key includes company. All operations use parameterized SQL.

Ingestion checks the event ID first (unchanged JSON is retry), then checks revision history (duplicate or conflict), then inserts a genuinely new revision. Only the highest revision moves the current pointer. All writes are committed together, so a crash/error can be retried safely. Rejected conflicts are rolled back rather than recorded as successful events.

The deliberately coarse company row lock is held until the transaction commits or rolls back. It covers first-write races and cross-document event ID conflicts as well as same-document races. Different companies have different lock rows. The tradeoff is limited write parallelism within each company; appropriate for this pilot. The service uses fresh direct connections and transaction-scoped row locks, not session locks.

The answer query joins current pointers to their exact revision before filtering visibility. It never searches history for a substitute. The latest revision of each document is independent of other documents, so contradictory evidence is reported rather than resolving by maximum revision across all documents.

## Deploy on Neon + a container host

See [DEPLOYMENT.md](DEPLOYMENT.md) for step-by-step cloud setup and how to collect evidence. The Dockerfile runs Uvicorn on the hosting platform's assigned port and copies the application, static web assets, scripts, migrations and fixture. The app uses `DATABASE_URL`; migrations use `MIGRATION_DATABASE_URL` when provided, otherwise `DATABASE_URL`. Direct Neon TLS connections simplify the pilot's migration and transaction execution. The row lock is transaction-scoped, so the algorithm does not depend on session state across requests.

Docker Compose remains the offline fallback. See [OPERATIONS.md](OPERATIONS.md) for the runbook, and [LIVE_REVIEW.md](LIVE_REVIEW.md) for the interview practice checklist and truthful AI disclosure guidance.

### Verify the hosted service

From a configured project checkout whose tokens match the hosted service:

```powershell
$base = "https://synq-fde-pilot-ci9f.onrender.com"
Invoke-RestMethod "$base/ready"
python -m scripts.replay --url $base
python -m scripts.smoke_check --url $base
python -m scripts.query alder_operations "Kite Bearings" --url $base
python -m scripts.query alder_finance "Kite Bearings" --url $base
python -m scripts.query birch_operations "Kite Bearings" --url $base
```

The final fixture's HTTP 409 is intentional. Do not use `--clean` on the seeded hosted database. For the operator only, with a private direct `DATABASE_URL` pointing to the same Neon database as the hosted API, the following creates a unique synthetic marker, independently checks the database, and confirms the exact returned citation:

```powershell
python -m scripts.deployment_check --url $base
```

For a new migration rehearsal, configure `REHEARSAL_DATABASE_URL` privately to an **empty disposable** database/schema and run `python -m scripts.rehearse`. This applies V1, records a sample event, applies V2, confirms data and citations survive, verifies deduplication, and verifies that re-running migrations is a no-op. Do not run this on the existing seeded pilot or nonempty rehearsal branch.

## Evidence status

**Initial hosted API deployment and Neon verification completed on 18 December 2026.**

- Hosted API: https://synq-fde-pilot-ci9f.onrender.com
- Swagger: https://synq-fde-pilot-ci9f.onrender.com/docs
- Readiness: https://synq-fde-pilot-ci9f.onrender.com/ready
- Neon PostgreSQL 18.7, Singapore; the pilot schema is on the production branch of the disposable project.
- Initial deployed code commit: `8146de938fd77b169c7cb19af8a558d435955744`.

Evidence:

| File | What it demonstrates |
| --- | --- |
| [local-tests.txt](evidence/local-tests.txt) | 10 real PostgreSQL 16.2 integration tests, including concurrency and rollback; assistant-executed during development |
| [local-http-smoke.txt](evidence/local-http-smoke.txt) | Actual local HTTP fixture replay and smoke checks |
| [local-migration-rehearsal.txt](evidence/local-migration-rehearsal.txt) | Actual Python migration rehearsal on local PostgreSQL |
| [neon-migration-evidence.txt](evidence/neon-migration-evidence.txt) | SQL-level Neon migration rehearsal on a separate branch and verified pilot migrations |
| [neon-local-api-verification.txt](evidence/neon-local-api-verification.txt) | Candidate-executed local HTTP API replay, smoke and deployment-marker checks against Neon |
| [hosted-api-verification.txt](evidence/hosted-api-verification.txt) | Render build/startup, candidate-executed hosted API checks, independent Neon marker verification |

The optional homepage was added after the initial hosted verification. Its syntax, route/authentication and simulated JavaScript interaction checks were performed in development (with database calls mocked where applicable). The evidence above establishes the original real database and hosted API checks; it does not establish a fresh 12-test run or browser verification of the final revision. Record any new final regression/hosted checks separately. No credentials are included in the repository.

## Operations, tradeoffs and limits

See [OPERATIONS.md](OPERATIONS.md) for readiness, error diagnosis, recovery and customer evidence verification. To stop a bad release, pause ingestion or return retryable failures and roll back the application image to a schema-compatible version; retain the database and accepted events. Never restore an older branch over the live data merely to roll back application code.

Known pilot limitations: static demo tokens, a coarse per-company write lock, application-enforced tenant/role isolation, literal question and payment-term extraction, and limited production hardening. Priorities for real customer deployment are managed credential rotation, least-privilege database roles/row-level security, bounded request sizes/timeouts, rate limits and connection pooling. The optional frontend is a thin client of the same API, not a separate authorization layer.

## AI assistance and live review

Coding assistants helped scaffold the service, design and implement tests, prepare documentation and develop the optional frontend. The candidate personally executed the local API and hosted fixture replay, nine-case smoke checks and independent Neon deployment-marker verification shown in the evidence. The original real PostgreSQL concurrency and rollback tests were assistant-executed during development; any later candidate-executed tests should be documented separately. The disclosure video should explain the work and personally verified behavior. See [LIVE_REVIEW.md](LIVE_REVIEW.md) for preparation.

## Key files

- `app/main.py`: HTTP boundary, bearer authentication integration, safe errors and homepage routing.
- `app/web/`: dependency-free HTML/CSS/JavaScript guided demo.
- `app/schemas.py`, `app/auth.py`: validation and credential-based isolation.
- `app/events.py`: atomic ingestion algorithm.
- `app/answers.py`: deterministic query and exact evidence extraction.
- `migrations/`: ordered, checksummed SQL.
- `scripts/`: credential generation, migrations, replay, smoke, deployment cross-check, rehearsal.
- `tests/`: executable integration tests including real overlapping requests and forced rollback; plus homepage and OpenAPI checks.
- `data/events.jsonl`: supplied synthetic event fixture.
- `evidence/`: labeled deployment, migration and test evidence.
