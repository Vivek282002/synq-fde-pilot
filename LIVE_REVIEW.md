# Candidate live review preparation

Open app/events.py first. Make sure you can explain these steps without any AI autocomplete.

1. HTTP sends Authorization and typed JSON; auth.py maps the token to a company and role. The company never comes from JSON.
2. app/events.py opens a transaction, obtains the company row lock, then checks event ID and revision history.
3. The same event payload (including different JSON key order) is retry. Changed payload under the same event ID is a conflict.
4. A new event ID with a previously seen revision compares the business fields only. Even stale revisions are retained, so an obsolete revision cannot be changed silently.
5. For a new revision, insert the history row and update the current pointer only when higher. A withdrawal is stored at its revision, not deleted. Record the event and commit. Any exception rolls back all three writes.
6. app/answers.py reads only the revision referenced by current_documents and scopes it by authenticated company/supplier/visibility. The full-line regex returns exact citations; disagreement means no net_days.

## Verify yourself before recording (not claims of prior verification)

- Run the fixture on a fresh database and re-run it without --clean.
- Query all four readers as appropriate. Compare the exact citations to data/events.jsonl. Confirm Alder Operations cannot see Wren and Alder Finance can.
- Run the real concurrency test with `python -m pytest -q -s tests/test_concurrency.py`. Explain why either request may acquire the lock first and why the max valid revision always wins.
- Run the rollback test: `python -m pytest -q -s tests/test_events.py::test_atomic_rollback_and_retry`.
- Read the entire ingestion and answer implementation. Without AI, modify a harmless copy of the code to accept a different line format (e.g., change the regex and add a test). Undo the practice change before submitting unless the brief is updated.
- Practice intentionally breaking the answer query in a copy (select history instead of current pointer) and explain why the security test fails. Never deploy the intentionally broken copy.
- Run actual Neon deployment checks and link your real evidence.

## Honest short video outline (speak in your own words)

"I used an AI coding assistant to help scaffold FastAPI, write the SQL migration and transaction logic, generate integration tests, and draft documentation. I reviewed the implementation and [describe exactly the tests YOU personally ran and their observed outputs]. The important design is that the company row lock makes the event check, revision check and writes atomic. I also verified [describe one genuine permission or concurrency case]. My remaining gap is [state the actual gap at submission time]."

Do not claim personal verification until you have done it. The assistant-generated integration-test evidence came from real local PostgreSQL runs. The candidate independently ran the local and hosted API fixture replay, nine smoke cases, and Neon deployment checks. Personal rerunning of concurrency and rollback tests is recommended before the interview.
