# Operations note

## Readiness and repeated failures

- Check /health (process), then /ready (database connection and migration-backed tables). Use TLS on the hosted API and direct Neon connections for this pilot.
- Check deployment revision, runtime process, port, secrets presence (never secret values), DB availability, schema migration versions, and safe error codes/SQLSTATE. No request payloads, headers, DB error details or excerpts are logged by the app. Configure the hosting proxy and DB logging similarly; do not enable SQL parameter logging, request-body capture or verbose traces in production.
- HTTP 409 means an upstream ID or revision conflict, not a transport retry. Preserve the upstream event identifier and ask the feed owner to reconcile it through an authorized channel. HTTP 503 can be retried with the identical event after service recovery. Use bounded exponential backoff and jitter. If commit succeeded but the response was lost, the retry is harmless. Never invent a new event ID to bypass a conflict.
- A high stale or duplicate count may indicate upstream ordering/retry noise. Monitor status counts, latency and DB connection pressure without supplier names or document text in logs.

## Rollback without losing received records

Pause/route away from the faulty application release, return temporary errors so the source retries, and roll back the **application image** to the last compatible version. Keep the same database and durable volume; do not delete the DB or restore an old branch over it. The supplied second migration is additive, so the earlier service can still read existing schema. Rehearse migrations on a disposable DB/branch and back up before future changes. For an incompatible migration, use a forward repair or an expand/contract migration. Reconcile any suspect committed events with the feed owner; never erase the revision history to hide a bad release.

## Explain an answer to a customer

Open the cited document ID and exact revision through their authorized document system, compare the exact payment-term line, and confirm that it is their current accessible revision. For conflicting evidence, show the visible citations and ask the procurement/finance owner to resolve the inconsistency upstream; select no value. Insufficient evidence means there is no accessible supporting line, not necessarily that no document exists. Do not tell Operations that a Finance-only document exists. For the synthetic fixture, Alder Operations sees 30 days from terms-02; Alder Finance sees a conflict; Birch sees 90 days from its own terms-01.

## Implementation choice and tradeoff

A per-company transaction row lock is easy to audit and covers races involving both event IDs and document revisions, including new docs. It reduces write concurrency within one tenant, but different companies proceed independently. The real concurrent test checks that revision 6 wins over 5 regardless of arrival ordering, and competing IDs/revisions do not bypass deduplication. A particularly important regression test changes a latest revision from Operations to Finance; querying visible historical rows instead of joining the latest pointer would wrongly leak old terms. The test prevents that. A forced DB trigger failure also demonstrates atomic rollback at the last write.

## Known gaps and next priorities

- The container was built and deployed on Render and the API verified against Neon. The pilot uses free-tier resources, so idle cold starts and service/connection limits may affect availability; use the local container fallback if needed. All test and migration evidence is clearly labeled by environment.
- Demo bearer tokens are static environment secrets; rotate after the exercise. Next: managed authentication/rotation, least-privilege database roles and PostgreSQL row-level security as defense in depth. The pilot isolates tenants/roles in the application queries.
- Bounded request sizes, sensible term/ID length limits, rate limiting, DB statement/lock timeouts and bounded connection pooling are next production hardening tasks. Pathological huge fields can exceed database index or Python numeric limits; normal synthetic fixture and expected business values are supported. A fixed company-level lock is not designed for bulk write throughput.
- The regex intentionally supports only the specified payment-term syntax and literal question. No OCR, connectors, LLM, frontend, source document download, or real customer integration.
