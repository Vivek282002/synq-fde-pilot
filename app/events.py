"""Ingestion is serialized per company, not globally."""
from psycopg.types.json import Jsonb
from app.database import connect
from app.schemas import Event

class Conflict(Exception):
    def __init__(self, code: str):
        self.code = code


def ingest(database_url: str, company: str, event: Event) -> str:
    payload = event.model_dump()
    business = {k: v for k, v in payload.items()
                if k not in ("event_id", "document_id", "revision")}
    # READ COMMITTED: statements after the lock see the previous holder's commit.
    # Returning inside this context still commits first. Any exception rolls back.
    with connect(database_url) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        conn.execute("SELECT company FROM companies WHERE company = %s FOR UPDATE", (company,))
        existing = conn.execute(
            "SELECT payload FROM feed_events WHERE company = %s AND event_id = %s",
            (company, event.event_id),
        ).fetchone()
        if existing:
            if existing["payload"] != payload:
                raise Conflict("event_id_conflict")
            return "retry"

        existing_revision = conn.execute(
            "SELECT business FROM document_revisions WHERE company = %s AND document_id = %s AND revision = %s",
            (company, event.document_id, event.revision),
        ).fetchone()
        if existing_revision:
            if existing_revision["business"] != business:
                raise Conflict("revision_conflict")
            status = "duplicate_revision"
        else:
            current = conn.execute(
                "SELECT revision FROM current_documents WHERE company = %s AND document_id = %s",
                (company, event.document_id),
            ).fetchone()
            status = "applied" if current is None or event.revision > current["revision"] else "stale"
            supplier_key = business["supplier"].strip().casefold() if event.operation == "upsert" else None
            conn.execute(
                "INSERT INTO document_revisions(company, document_id, revision, business, supplier_key) VALUES (%s, %s, %s, %s, %s)",
                (company, event.document_id, event.revision, Jsonb(business), supplier_key),
            )
            if status == "applied":
                conn.execute(
                    """INSERT INTO current_documents(company, document_id, revision) VALUES (%s, %s, %s)
                       ON CONFLICT (company, document_id) DO UPDATE SET revision = EXCLUDED.revision
                       WHERE current_documents.revision < EXCLUDED.revision""",
                    (company, event.document_id, event.revision),
                )
        conn.execute(
            "INSERT INTO feed_events(company, event_id, payload, status) VALUES (%s, %s, %s, %s)",
            (company, event.event_id, Jsonb(payload), status),
        )
        return status
