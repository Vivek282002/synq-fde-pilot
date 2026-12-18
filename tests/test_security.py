from tests.helpers import event, post, ask, state


def test_auth_and_scope(api):
    client, _ = api
    assert client.post("/events", json=event()).status_code == 401
    assert client.post("/events", json=event(), headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert post(api, event(), "alder_operations").status_code == 403
    assert ask(api, identity="alder_feed").status_code == 403
    state(post(api, event(), "alder_feed"), "applied")
    state(post(api, event(days=90), "birch_feed"), "applied")
    assert ask(api).json()["net_days"] == 30
    assert ask(api, identity="birch_finance").json()["net_days"] == 90
    state(post(api, event("restricted", rev=2, days=45, visibility="finance")), "applied")
    denied = ask(api).json()
    assert denied == ask(api, supplier="no such supplier").json() == {"status": "insufficient_evidence", "citations": []}
    assert ask(api, identity="alder_finance").json()["net_days"] == 45
    assert ask(api, identity="birch_operations").json()["net_days"] == 90
    # A change of supplier in latest revision must not expose older matching supplier.
    state(post(api, event("rename", rev=3, supplier="New Supplier")), "applied")
    assert ask(api, identity="alder_finance").json()["status"] == "insufficient_evidence"
