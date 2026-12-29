import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select

from src.backend import booking
from src.backend.core import AuditEvent
from src.backend.inventory import Reservation
from src.backend.payments import PaymentTransaction as Payment

from .test_guests import profile


def payload(**changes):
    return (
        dict(
            profile=profile,
            arrival="2030-06-10",
            departure="2030-06-12",
            party=2,
            type_id=3,
            request_id=uuid.uuid4().hex,
        )
        | changes
    )


def hold(c, **changes):
    res = c.post("/api/holds", json=payload(**changes))
    assert res.is_success, res.text
    return res.json()


def pay(c, h, mode="approve", key=None):
    return c.post(
        f"/api/holds/{h['id']}/pay",
        json=dict(mode=mode, attempt_id=key or uuid.uuid4().hex),
    )


def confirm(c, **params):
    response = pay(c, hold(c, **params)).json()
    return {k: response[k] for k in ("reference", "code")}


def test_expiry_retry_and_release(browser, clock):
    a, b = browser(), browser()
    h = hold(a)
    assert h["expires_at"] - h["now"] == 300
    assert hold(a)["id"] == h["id"]
    assert a.post("/api/holds", json=payload(type_id=1)).status_code == 409
    assert pay(b, h).status_code == 404
    clock[0] += 240
    assert pay(a, h, "decline").json()["payment"] == "Failed"
    assert a.get("/api/holds/current").json()["expires_at"] == h["expires_at"]
    clock[0] += 60
    assert pay(a, h).status_code == 409
    assert a.get("/api/holds/current").json() is None
    next_hold = hold(b)
    assert (
        b.post(f"/api/holds/{next_hold['id']}/release").json()["status"] == "Cancelled"
    )
    assert hold(a)["status"] == "Pending"


def test_idempotency_and_secret(browser, db):
    a = browser()
    h = hold(a, request_id="same-key")
    assert (
        a.post("/api/holds", json=payload(request_id="same-key", party=1)).status_code
        == 409
    )
    res = pay(a, h, key="attempt-123").json()
    repeat = pay(a, h, key="attempt-123").json()
    assert repeat["replayed"] and "code" not in repeat
    assert pay(a, h, "decline", "attempt-123").status_code == 409
    assert db.scalar(select(func.count()).select_from(Payment)) == 1
    r = db.get(Reservation, h["id"])
    assert r.code_hash.startswith("$argon2id$") and r.code_hash != res["code"]
    assert all(
        res["code"] not in str(row.__dict__) for row in db.scalars(select(AuditEvent))
    )


def together(actions):
    barrier = Barrier(len(actions))

    def run(f):
        barrier.wait(timeout=10)
        return f()

    with ThreadPoolExecutor(len(actions)) as pool:
        return list(pool.map(run, actions))


def test_last_room_and_double_payment(browser, db, clock):
    for day in range(1, 21):
        if day == 11:
            clock[0] += 61
        clients = [browser(), browser()]
        data = payload(arrival=f"2030-07-{day:02}", departure=f"2030-07-{day + 1:02}")
        res = together([lambda c=c: c.post("/api/holds", json=data) for c in clients])
        assert sorted(r.status_code for r in res) == [200, 409]
        if day == 1:
            index = 0 if res[0].is_success else 1
            c, h = clients[index], res[index].json()
            paid = together([lambda: pay(c, h, key="race-key-01") for _ in range(2)])
            assert sum("code" in r.json() for r in paid) == 1
    assert db.scalar(select(func.count()).select_from(Payment)) == 1


def test_uncertain(browser, db):
    c = browser()
    h = hold(c)
    assert pay(c, h, "uncertain").json()["payment"] == "NeedsReconciliation"
    assert pay(c, h).status_code == 409
    assert db.scalar(select(Payment)).status == "NeedsReconciliation"


def test_late_success(browser, clock, monkeypatch, db):
    c = browser()
    h = hold(c)
    issue = booking.issue_code

    def delay(r):
        clock[0] += 300
        return issue(r)

    monkeypatch.setattr(booking, "issue_code", delay)
    r = pay(c, h)
    assert r.json() == {"status": "Expired", "payment": "Reversed"}
    assert db.get(Reservation, h["id"]).code_hash is None
    assert list(db.scalars(select(Payment.status).order_by(Payment.id))) == [
        "Successful",
        "Reversed",
    ]


def test_failed_commit(browser, app, db):
    c = browser()
    h = hold(c)

    def fail():
        raise RuntimeError("injected failure")

    app.state.before_commit = fail
    res = pay(c, h)
    assert res.status_code == 503 and "code" not in res.text
    assert db.get(Reservation, h["id"]).status == "Pending"
    assert list(db.scalars(select(Payment.status).order_by(Payment.id))) == [
        "Successful",
        "Reversed",
    ]


def test_contact_throttle(browser, monkeypatch):
    import src.backend.booking as service

    monkeypatch.setattr(service, "WRITE_LIMIT", 2)
    c = browser()
    h = hold(c)
    assert hold(c)["id"] == h["id"]
    assert c.post("/api/holds", json=payload()).status_code == 429
    assert pay(c, h, "decline").is_success and pay(c, h, "decline").is_success
    assert pay(c, h).status_code == 429
