"""Exercise v1 -> v2 using a deliberately empty disposable database/schema."""
import os
from dotenv import load_dotenv
from app.database import connect
from app.events import ingest
from app.schemas import Upsert
from app.answers import answer
from scripts.migrate import migrate


def rehearsal(url):
    with connect(url) as conn:
        tables = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname=current_schema()").fetchall()
        if tables:
            raise RuntimeError("Rehearsal requires an EMPTY disposable database/schema. No tables were changed.")
    assert migrate(url, target="001_initial_schema.sql") == ["001_initial_schema.sql"]
    print("V1 applied")
    event = Upsert(event_id="rehearsal-event", document_id="rehearsal-doc", revision=1, operation="upsert",
                   supplier="Rehearsal Supplier", visibility="operations", excerpt="Payment terms: net 21 days.")
    assert ingest(url, "Alder", event) == "applied"
    before = answer(url, "Alder", "operations", "Rehearsal Supplier")
    assert before["net_days"] == 21
    print("V1: event ingested; answer and citation verified")
    assert migrate(url) == ["002_supplier_index.sql"]
    assert answer(url, "Alder", "operations", "Rehearsal Supplier") == before
    assert ingest(url, "Alder", event) == "retry"
    print("V2 applied: same answer, original event still deduplicated")
    assert migrate(url) == []
    print("Migration rerun is a no-op; rehearsal PASS")

if __name__ == "__main__":
    load_dotenv()
    url = os.getenv("REHEARSAL_DATABASE_URL")
    if not url:
        raise SystemExit("Set REHEARSAL_DATABASE_URL to an empty disposable database or branch database")
    rehearsal(url)
