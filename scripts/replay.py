"""Replay fixture file in order. Never print token, request payload or response evidence."""
import argparse
import json
from pathlib import Path
import httpx
from app.config import Settings

FIXTURE = Path(__file__).resolve().parents[1] / "data" / "events.jsonl"
EXPECTED = ["applied", "applied", "applied", "stale", "retry", "duplicate_revision",
            "applied", "applied", "stale", "applied", "applied", "revision_conflict"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--clean", action="store_true", help="Assert exact statuses for original fixture on fresh database")
    args = parser.parse_args()
    settings = Settings.from_env()
    failures = 0
    with httpx.Client(base_url=args.url, timeout=30) as client:
        for number, line in enumerate(FIXTURE.read_text(encoding="utf-8").splitlines(), 1):
            item = json.loads(line)
            result = client.post("/events", json=item["event"], headers={"Authorization": f"Bearer {settings.tokens[item['feed']]}"})
            body = result.json()
            status = body.get("status") or body.get("detail")
            print(f"{number:02d} {item['feed']}: HTTP {result.status_code} {status}")
            expected = EXPECTED[number - 1]
            ok = (result.status_code == 409 and status == "revision_conflict") if number == len(EXPECTED) else (result.is_success and status in EXPECTED[:6])
            if args.clean:
                ok = ok and status == expected
            if not ok:
                failures += 1
    if failures:
        raise SystemExit(f"Replay had {failures} unexpected result(s)")
    print("Replay complete; final 409 is intentional.")

if __name__ == "__main__":
    main()
