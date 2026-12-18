"""Run after fixture replay on a fresh sandbox. Successful answers prove DB reads."""
import argparse
import httpx
from app.config import Settings

CASES = [
    ("alder_operations", "Kite Bearings", "answered", 30, {("terms-02", 1, "Payment terms: net 30 days.")}),
    ("alder_finance", "Kite Bearings", "conflicting_evidence", None, {("terms-01", 3, "Payment terms: net 45 days."), ("terms-02", 1, "Payment terms: net 30 days.")}),
    ("birch_operations", "Kite Bearings", "answered", 90, {("terms-01", 1, "Payment terms: net 90 days.")}),
    ("birch_finance", "Kite Bearings", "answered", 90, {("terms-01", 1, "Payment terms: net 90 days.")}),
    ("alder_operations", "Finch Metals", "insufficient_evidence", None, set()),
    ("alder_finance", "Cedar Components", "insufficient_evidence", None, set()),
    ("alder_operations", "Wren Plastics", "insufficient_evidence", None, set()),
    ("alder_finance", "Wren Plastics", "answered", 75, {("terms-05", 2, "Payment terms: net 75 days.")}),
    ("birch_finance", "Wren Plastics", "insufficient_evidence", None, set()),
]


def check(client, tokens):
    ready = client.get("/ready")
    assert ready.status_code == 200 and ready.json()["database"] == "postgresql", "Readiness failed"
    print("GET /ready: HTTP 200; PostgreSQL schema readable")
    for role, supplier, status, days, expected_citations in CASES:
        result = client.post("/answers", json={"supplier": supplier, "question": "What are the payment terms?"},
                             headers={"Authorization": f"Bearer {tokens[role]}"})
        assert result.status_code == 200, "Answer request failed"
        body = result.json()
        assert body["status"] == status, "Unexpected answer status"
        assert body.get("net_days") == days and (days is not None or "net_days" not in body), "Unexpected selected value"
        assert {(c["document_id"], c["revision"], c["line"]) for c in body["citations"]} == expected_citations, "Incorrect citations"
        print(f"{role} / {supplier}: HTTP 200 {status}; citations verified")
    print("Smoke check PASS")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    with httpx.Client(base_url=args.url, timeout=30) as client:
        check(client, Settings.from_env().tokens)

if __name__ == "__main__":
    main()
