from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from app.database import connect
from tests.helpers import event, post, ask


def race(api, payloads):
    barrier = Barrier(len(payloads))
    def send(payload):
        barrier.wait(timeout=10)
        response = post(api, payload)
        return response.status_code, response.json().get("status") or response.json().get("detail")
    with ThreadPoolExecutor(max_workers=len(payloads)) as pool:
        return list(pool.map(send, payloads))


def test_concurrent_revision_order_and_dedup(api, db_url):
    # Requests start together, each endpoint creates a separate real PG connection.
    outcomes = race(api, [event("low", rev=5), event("high", rev=6, days=60)])
    assert outcomes[1] == (200, "applied")
    assert outcomes[0] in [(200, "applied"), (200, "stale")]
    same = event("same", rev=7, days=70)
    retries = race(api, [same, same])
    assert sorted(retries) == [(200, "applied"), (200, "retry")]
    duplicate = race(api, [event("copy1", rev=8, days=80), event("copy2", rev=8, days=80)])
    assert sorted(duplicate) == [(200, "applied"), (200, "duplicate_revision")]
    conflicts = race(api, [event("c1", rev=9, days=90), event("c2", rev=9, days=91)])
    assert sorted(conflicts) == [(200, "applied"), (409, "revision_conflict")]
    id_conflicts = race(api, [event("same-id", rev=10, days=100), event("same-id", rev=11, days=110)])
    assert sorted(id_conflicts) == [(200, "applied"), (409, "event_id_conflict")]
    winner = 10 if id_conflicts[0][0] == 200 else 11
    with connect(db_url) as conn:
        current = conn.execute("SELECT revision FROM current_documents WHERE company='Alder' AND document_id='d1'").fetchone()
        count = conn.execute("SELECT count(*) AS n FROM feed_events").fetchone()["n"]
        assert current["revision"] == winner and count == 7
        assert conn.execute("SELECT count(*) AS n FROM document_revisions").fetchone()["n"] == 6
    assert ask(api).json()["net_days"] == winner * 10
    print(f"Concurrent revisions {outcomes}; retries {retries}; duplicates {duplicate}; revision conflicts {conflicts}; ID conflicts {id_conflicts}; final revision={winner}; accepted events={count}")
