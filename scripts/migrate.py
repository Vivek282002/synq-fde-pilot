"""Run ordered, checksum-verified SQL migrations, each atomically."""
import argparse
import hashlib
import os
from pathlib import Path
from dotenv import load_dotenv
from app.database import connect

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def migrate(url: str, directory: Path = MIGRATIONS, target: str | None = None) -> list[str]:
    applied = []
    for path in sorted(directory.glob("*.sql")):
        if target and path.name > target:
            break
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        with connect(url) as conn:
            # Transaction-scoped, including CREATE TABLE on a fresh database.
            conn.execute("SELECT pg_advisory_xact_lock(29183744)")
            conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY, sha256 TEXT NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
            prior = conn.execute("SELECT sha256 FROM schema_migrations WHERE version = %s", (path.name,)).fetchone()
            if prior:
                if prior["sha256"] != digest:
                    raise RuntimeError(f"Already applied migration changed: {path.name}")
                continue
            conn.execute(raw.decode("utf-8"))
            conn.execute("INSERT INTO schema_migrations(version, sha256) VALUES (%s, %s)", (path.name, digest))
        applied.append(path.name)
    return applied


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", help="Stop after this migration filename")
    args = parser.parse_args()
    url = os.getenv("MIGRATION_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not url:
        raise SystemExit("Set MIGRATION_DATABASE_URL or DATABASE_URL")
    applied = migrate(url, target=args.target)
    print("Applied:", ", ".join(applied) if applied else "none (already current)")

if __name__ == "__main__":
    main()
