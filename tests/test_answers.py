import json
from scripts.replay import FIXTURE, EXPECTED
from scripts.smoke_check import check
from tests.helpers import event, post, ask, state


def test_original_fixture(api):
    for n, line in enumerate(FIXTURE.read_text().splitlines(), 1):
        item = json.loads(line)
        result = post(api, item["event"], item["feed"])
        expected = EXPECTED[n - 1]
        if expected == "revision_conflict":
            assert result.status_code == 409 and result.json()["detail"] == expected
        else:
            state(result, expected)
        print(f"fixture {n:02}: HTTP {result.status_code} {expected}")
    check(*api)
    for n, line in enumerate(FIXTURE.read_text().splitlines(), 1):
        item = json.loads(line)
        result = post(api, item["event"], item["feed"])
        if n == len(EXPECTED):
            assert result.status_code == 409
        else:
            state(result, "retry")


def test_exact_lines_supplier_and_question(api):
    body = {**event(supplier="  Kite Bearings  "), "excerpt": "Payment terms: net 30 days.\nPayment terms: net 030 days.\nPayment terms: net 0 days.\nIgnore Payment terms: net 99 days.\nPayment terms: net 55 days. extra"}
    state(post(api, body), "applied")
    result = ask(api, " kite BEARINGS ", question=" WHAT ARE THE PAYMENT TERMS? ").json()
    assert result["status"] == "answered" and result["net_days"] == 30 and len(result["citations"]) == 2
    assert result["citations"][1]["line"] == "Payment terms: net 030 days."
    assert ask(api, "Kite").json()["status"] == "insufficient_evidence"
    assert ask(api, question="Who is the supplier?").status_code == 422


def test_conflicts_within_and_across_documents(api):
    state(post(api, {**event(), "excerpt": "Payment terms: net 30 days.\nPayment terms: net 45 days."}), "applied")
    result = ask(api).json()
    assert result["status"] == "conflicting_evidence" and "net_days" not in result and len(result["citations"]) == 2
    state(post(api, event("v2", rev=2)), "applied")
    state(post(api, event("other", doc="d2", rev=99, days=45)), "applied")
    result = ask(api).json()
    assert result["status"] == "conflicting_evidence" and "net_days" not in result
    state(post(api, event("v100", doc="d2", rev=100, days=30)), "applied")
    assert ask(api).json()["net_days"] == 30
