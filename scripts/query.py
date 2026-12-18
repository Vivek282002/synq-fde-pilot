"""Authorized demo CLI: outputs only the evidence visible to the chosen reader."""
import argparse
import json
import httpx
from app.config import Settings, IDENTITIES


def main():
    p = argparse.ArgumentParser()
    p.add_argument("reader", choices=[name for name, (_, role) in IDENTITIES.items() if role != "feed"])
    p.add_argument("supplier")
    p.add_argument("--url", default="http://127.0.0.1:8000")
    args = p.parse_args()
    token = Settings.from_env().tokens[args.reader]
    r = httpx.post(args.url.rstrip("/") + "/answers", headers={"Authorization": f"Bearer {token}"},
                   json={"supplier": args.supplier, "question": "What are the payment terms?"}, timeout=30)
    print(f"HTTP {r.status_code}")
    print(json.dumps(r.json(), indent=2))
    r.raise_for_status()

if __name__ == "__main__":
    main()
