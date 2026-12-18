def event(eid="e1", doc="d1", rev=1, days=30, visibility="operations", supplier="Kite Bearings"):
    return {"event_id": eid, "document_id": doc, "revision": rev, "operation": "upsert", "supplier": supplier,
            "visibility": visibility, "excerpt": f"Payment terms: net {days} days."}


def post(api, payload, identity="alder_feed"):
    client, tokens = api
    return client.post("/events", json=payload, headers={"Authorization": f"Bearer {tokens[identity]}"})


def ask(api, supplier="Kite Bearings", identity="alder_operations", question="What are the payment terms?"):
    client, tokens = api
    return client.post("/answers", json={"supplier": supplier, "question": question},
                       headers={"Authorization": f"Bearer {tokens[identity]}"})


def state(result, expected):
    assert result.status_code == 200
    assert result.json() == {"status": expected}
