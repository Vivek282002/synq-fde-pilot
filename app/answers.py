"""Deterministic evidence extraction; no model or fallback to older revisions."""
import re
from app.database import connect

TERM = re.compile(r"Payment terms: net ([0-9]+) days\.")
SUPPORTED_QUESTION = "what are the payment terms?"


def answer(database_url: str, company: str, role: str, supplier: str) -> dict:
    # A single SQL statement reads a consistent committed snapshot. The join to
    # the current pointer happens before supplier and visibility filtering.
    with connect(database_url) as conn:
        rows = conn.execute(
            """SELECT r.document_id, r.revision, r.business->>'excerpt' AS excerpt
               FROM current_documents c JOIN document_revisions r
                 ON (c.company, c.document_id, c.revision) = (r.company, r.document_id, r.revision)
               WHERE c.company = %s AND r.supplier_key = %s
                 AND r.business->>'operation' = 'upsert'
                 AND (r.business->>'visibility' = 'operations' OR
                      (%s = 'finance' AND r.business->>'visibility' = 'finance'))
               ORDER BY r.document_id""",
            (company, supplier.strip().casefold(), role),
        ).fetchall()
    citations, values = [], set()
    for row in rows:
        for line in row["excerpt"].splitlines():
            match = TERM.fullmatch(line)
            if not match:
                continue
            # Normalize leading zeros without conversion of an unbounded integer.
            digits = match.group(1).lstrip("0")
            if not digits:
                continue
            values.add(digits)
            citations.append({"document_id": row["document_id"], "revision": row["revision"], "line": line})
    if not values:
        return {"status": "insufficient_evidence", "citations": []}
    if len(values) > 1:
        return {"status": "conflicting_evidence", "citations": citations}
    return {"status": "answered", "net_days": int(next(iter(values))), "citations": citations}
