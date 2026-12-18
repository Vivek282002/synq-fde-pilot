# Procurement Evidence Pilot

A small FastAPI + PostgreSQL service for current supplier payment terms with exact, authorized citations. Uses the supplied synthetic Alder/Birch event feed. No LLM, frontend or vector database required.

## Quick start — Windows PowerShell (Docker Desktop running)

Prerequisites: Python 3.12, Docker Desktop (for local fallback), and a terminal opened in this folder. The repo contains no credentials. A fresh environment is recommended.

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

The `--clean` assertion requires a new DB; repeat without it. The last fixture returns an intentional HTTP 409 every time. The second replay returns retry for all previously accepted events. The deployment check adds a unique, synthetic marker to the sandbox. Swagger UI: http://127.0.0.1:8000/docs (Authorization header accepts `Bearer YOUR_TOKEN`; don't show real token in recordings).

Alternative if PostgreSQL is installed without Docker: create a disposable database, set the correct local DATABASE_URL in `.env`, run `python -m scripts.migrate`, then `python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log`. Keep the database running. No Docker needed for local Python execution.

Stop local containers without deleting records: `docker compose down`. **Do not run** `docker compose down -v` on a database that holds data you need.

## Integration tests (real PostgreSQL)

Use a dedicated disposable local database, not your submission database. From PowerShell:

```powershell
docker compose exec db createdb -U pilot pilot_tests
$db = ((Get-Content .env | Where-Object { $_ -like 'DATABASE_URL=*' }) -replace '^DATABASE_URL=', '')
$env:TEST_DATABASE_URL = $db -replace '/pilot$', '/pilot_tests'
python -m pytest -q -s
```

These commands assume the generated local URL has not yet been replaced with a cloud URL. If you already changed it, set TEST_DATABASE_URL privately to the correct local test database URL instead. The database only needs to be created once. On other operating systems set TEST_DATABASE_URL in your shell or .env without exposing it. Each test creates its own random PostgreSQL schema, runs migrations, and drops only that schema on exit. Use a direct connection with permission to create schemas. The tests intentionally fail when TEST_DATABASE_URL is absent; they never silently use a mock or the application database.

Concurrency test starts simultaneous HTTP requests using a thread barrier; each request opens a separate real DB connection. It checks highest revision, exact retry, duplicate revisions, stale-history conflicts and same-ID/different-content conflicts. The test prints actual statuses and winner. The failure-injection test uses a DB trigger to raise an exception on the last write, then verifies all three tables are unchanged before successfully retrying.

## HTTP API

| Endpoint | Identity | Result |
| --- | --- | --- |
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

See [DEPLOYMENT.md](DEPLOYMENT.md) for step-by-step cloud setup and how to collect evidence. Docker Compose remains the offline fallback. See [OPERATIONS.md](OPERATIONS.md) for the runbook, and [LIVE_REVIEW.md](LIVE_REVIEW.md) for the interview practice checklist and truthful AI disclosure guidance.

## Evidence status

**Deployed and verified on 18 December 2026.**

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

The provided deployment is already seeded. Do not run `--clean` against it. See DEPLOYMENT.md for credentials and fresh local fallback instructions. The source contains no credentials; temporary demo token access should be shared privately with reviewers if requested. The candidate records their own AI-disclosure video.

## Key files

- `app/main.py`: HTTP boundary and safe errors.
- `app/schemas.py`, `app/auth.py`: validation and credential-based isolation.
- `app/events.py`: atomic ingestion algorithm.
- `app/answers.py`: deterministic query and exact evidence extraction.
- `migrations/`: ordered, checksummed SQL.
- `scripts/`: credential generation, migrations, replay, smoke, deployment cross-check, rehearsal.
- `tests/`: executable integration tests including real overlapping requests and forced rollback.
