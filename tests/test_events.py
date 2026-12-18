from app.database import connect
from tests.helpers import event, post, ask, state


def test_withdraw_stale_restore(api):
    state(post(api, event()), "applied")
    state(post(api, {"event_id": "withdraw", "document_id": "d1", "revision": 4, "operation": "withdraw"}), "applied")
    state(post(api, event("delayed", rev=3)), "stale")
    assert ask(api).json() == {"status": "insufficient_evidence", "citations": []}
    state(post(api, event("restore", rev=5, days=60)), "applied")
    assert ask(api).json()["net_days"] == 60


def test_retries_and_conflicts(api, db_url):
    original = event()
    state(post(api, original), "applied")
    state(post(api, dict(reversed(list(original.items())))), "retry")
    assert post(api, {**original, "document_id": "other"}).status_code == 409
    state(post(api, event("new", rev=3, days=45)), "applied")
    state(post(api, event("stale", rev=2, days=35)), "stale")
    state(post(api, event("stale-copy", rev=2, days=35)), "duplicate_revision")
    state(post(api, event("stale-copy", rev=2, days=35)), "retry")
    conflict = post(api, event("bad", rev=2, days=36))
    assert conflict.status_code == 409 and conflict.json()["detail"] == "revision_conflict"
    assert ask(api).json()["net_days"] == 45
    with connect(db_url) as conn:
        assert conn.execute("SELECT count(*) AS n FROM feed_events").fetchone()["n"] == 4
        assert conn.execute("SELECT count(*) AS n FROM document_revisions").fetchone()["n"] == 3


def test_malformed_input_is_safe(api, db_url):
    from copy import deepcopy
    invalid = [{**event(), "revision": 0}, {**event(), "revision": True}, {**event(), "revision": "1"},
               {**event(), "company": "Birch"}, {**event(), "operation": "withdraw"}, {**event(), "event_id": " "},
               {**event(), "visibility": "secret"}, {**event(), "excerpt": "private\x00text"}]
    missing = deepcopy(event()); missing.pop("excerpt"); invalid.append(missing)
    for body in invalid:
        res = post(api, body)
        assert res.status_code == 422 and res.json() == {"detail": "invalid_request"}
    with connect(db_url) as conn:
        assert conn.execute("SELECT count(*) AS n FROM feed_events").fetchone()["n"] == 0
        assert conn.execute("SELECT count(*) AS n FROM document_revisions").fetchone()["n"] == 0
    state(post(api, event()), "applied")


def test_atomic_rollback_and_retry(api, db_url):
    # Force a real DB failure at the last write, after revision/current pointer inserts.
    with connect(db_url) as conn:
        conn.execute("""CREATE FUNCTION fail_event() RETURNS trigger LANGUAGE plpgsql AS $$
                        BEGIN RAISE EXCEPTION 'test failure'; END; $$""")
        conn.execute("CREATE TRIGGER fail_write BEFORE INSERT ON feed_events FOR EACH ROW EXECUTE FUNCTION fail_event()")
    r = post(api, event())
    assert r.status_code == 503 and r.json() == {"detail": "database_unavailable"}
    with connect(db_url) as conn:
        for table in ("feed_events", "document_revisions", "current_documents"):
            assert conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"] == 0
        conn.execute("DROP TRIGGER fail_write ON feed_events")
    state(post(api, event()), "applied")
    state(post(api, event()), "retry")
