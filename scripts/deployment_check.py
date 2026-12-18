"""Cross-check a unique synthetic API write against the configured database."""
import argparse
from uuid import uuid4
from psycopg.conninfo import conninfo_to_dict
import httpx
from app.config import Settings
from app.database import connect


def verify(client, settings, allow_local=False):
    host = conninfo_to_dict(settings.database_url).get("host", "")
    neon = host.endswith(".neon.tech")
    if not neon and not allow_local:
        raise RuntimeError("DATABASE_URL does not name a Neon endpoint. Use --allow-local only for local rehearsal.")
    label = "Neon endpoint" if neon else "LOCAL PostgreSQL (not Neon)"
    unique = "deployment-smoke-" + uuid4().hex
    body = {"event_id": unique, "document_id": unique, "revision": 1, "operation": "upsert",
            "supplier": unique, "visibility": "operations", "excerpt": "Payment terms: net 17 days."}
    result = client.post("/events", json=body,
                         headers={"Authorization": f"Bearer {settings.tokens['alder_feed']}"})
    assert result.status_code == 200 and result.json()["status"] == "applied"
    # Independent connection using the private configured URL: same unique write.
    with connect(settings.database_url) as conn:
        row = conn.execute(
            """SELECT e.status, c.revision FROM feed_events e JOIN current_documents c
               ON e.company = c.company AND e.payload->>'document_id' = c.document_id
               WHERE e.company = 'Alder' AND e.event_id = %s""", (unique,)
        ).fetchone()
        assert row == {"status": "applied", "revision": 1}, "API write not found in configured database"
        version = conn.execute("SELECT current_setting('server_version') AS version").fetchone()["version"]
    result = client.post("/answers", json={"supplier": unique, "question": "What are the payment terms?"},
                         headers={"Authorization": f"Bearer {settings.tokens['alder_operations']}"})
    assert result.status_code == 200 and result.json() == {"status": "answered", "net_days": 17,
        "citations": [{"document_id": unique, "revision": 1, "line": "Payment terms: net 17 days."}]}
    print(f"{label}; PostgreSQL {version}")
    print(f"Unique marker: {unique}")
    print("API accepted marker; independent DB connection verified recorded event and current revision.")
    print("API read the same marker and returned the exact citation. Deployment check PASS")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--allow-local", action="store_true")
    args = p.parse_args()
    with httpx.Client(base_url=args.url, timeout=30) as client:
        verify(client, Settings.from_env(), args.allow_local)

if __name__ == "__main__":
    main()
