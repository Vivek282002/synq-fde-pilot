"""Write unique temporary credentials locally; does not print secrets."""
from pathlib import Path
from secrets import token_urlsafe
from app.config import IDENTITIES


def main():
    password = token_urlsafe(32)
    path = Path(".env")
    try:
        with path.open("x", encoding="utf-8") as out:
            out.write(f"POSTGRES_PASSWORD={password}\n")
            out.write(f"DATABASE_URL=postgresql://pilot:{password}@127.0.0.1:5432/pilot\n")
            out.write("# MIGRATION_DATABASE_URL=\n")
            for name in IDENTITIES:
                out.write(f"TOKEN_{name.upper()}={token_urlsafe(32)}\n")
    except FileExistsError:
        raise SystemExit(".env already exists; will not overwrite credentials")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    print("Created .env with six unique demo tokens. Keep it private.")

if __name__ == "__main__":
    main()
