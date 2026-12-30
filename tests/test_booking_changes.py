from datetime import date

import pytest
from sqlalchemy import select

from src.backend.inventory import Guest, Reservation, arrival_at, no_show_at

from .test_booking import Payment, confirm, hold, together


def view(c, access):
    return c.post("/api/bookings/view", json=access)


def update(c, access, **args):
    data = dict(
        version=2,
        arrival="2030-06-10",
        departure="2030-06-13",
        party=2,
        contact="contact@example.org",
        mode="approve",
        request_id="change-01",
    )
    return c.post("/api/bookings/change", json=data | access | args)


def cancel(c, access, version=2):
    return c.post(
        "/api/bookings/cancel",
        json=access | dict(version=version, request_id="cancel-01"),
    )


def test_isolation_reissue_and_guessing(browser, clock):
    c = browser()
    a = confirm(c, type_id=1)
    b = confirm(c, type_id=2)
    wrong = a | dict(code=b["code"])
    for i in range(6):
        assert view(c, wrong).status_code == (429 if i == 5 else 403)
    clock[0] += 61
    assert "guest_id" not in view(c, a).json()
    assert c.get("/api/guests/1").status_code == 401
    ref = dict(reference=a["reference"])
    assert view(browser("manager"), ref).status_code == 403
    desk = browser("desk")
    assert view(desk, ref).is_success
    assert (
        desk.post("/api/bookings/reset", json=ref | dict(verified=False)).status_code
        == 422
    )
    replacement = desk.post(
        "/api/bookings/reset", json=ref | dict(verified=True)
    ).json()
    assert view(c, a).status_code == 403 and view(c, replacement).is_success


def test_changes_and_money(browser, db):
    c = browser()
    a = confirm(c)
    assert update(c, a, mode="decline").json()["payment"] == "Failed"
    assert view(c, a).json()["departure"] == "2030-06-12"
    assert update(c, a, request_id="change-02").json()["difference"] == "89.000"
    assert update(c, a, request_id="change-02").json()["replayed"]
    assert update(c, a, request_id="change-02", party=1).status_code == 409
    assert (
        update(c, a, request_id="change-03", version=3, departure="2030-06-11").json()[
            "difference"
        ]
        == "-178.000"
    )
    assert db.get(Guest, 1).email != "contact@example.org"
    assert cancel(c, a, 4).json()["refund"] == "89.000"
    assert cancel(c, a, 4).json()["replayed"]
    refunds = list(db.scalars(select(Payment).where(Payment.kind == "Refund")))
    assert sum(p.amount for p in refunds) == 267000
    assert all(p.original_id and p.status == "Refunded" for p in refunds)


@pytest.mark.parametrize(
    "offset,refund", [(-86400, "178.000"), (-86399, "0.000"), (0, None)]
)
def test_cutoff(browser, clock, offset, refund):
    a = browser()
    b = browser()
    key = confirm(a)
    move = confirm(b, type_id=1)
    clock[0] = arrival_at(date(2030, 6, 10)) + offset
    assert update(b, move).is_success == (offset <= -86400)
    r = cancel(a, key)
    if refund is None:
        assert r.status_code == 409
    else:
        assert r.json()["refund"] == refund


def test_conflict_and_rollback(browser, app, db):
    c = browser()
    access = confirm(c)
    hold(browser(), arrival="2030-06-12", departure="2030-06-14")
    assert update(c, access).status_code == 409
    assert view(c, access).json()["total"] == "178.000"

    def fail():
        raise RuntimeError("commit")

    app.state.before_commit = fail
    assert (
        update(c, access, arrival="2030-06-08", departure="2030-06-12").status_code
        == 503
    )
    assert view(c, access).json()["arrival"] == "2030-06-10"
    assert "Reversed" in db.scalars(select(Payment.status)).all()


def test_no_show(browser, clock, db):
    c = browser()
    access = confirm(c, departure="2030-06-15")
    clock[0] = no_show_at(date(2030, 6, 10)) - 1
    assert view(c, access).json()["status"] == "Confirmed"
    clock[0] += 1
    assert view(c, access).json()["status"] == "NoShow"
    assert cancel(c, access).status_code == 409
    assert len(list(db.scalars(select(Payment)))) == 1
    assert hold(browser(), arrival="2030-06-11", departure="2030-06-13")


def test_concurrent_cancellation(browser, db):
    a = browser()
    access = confirm(a)
    other = browser()
    responses = together([lambda: cancel(a, access), lambda: cancel(other, access)])
    assert sum("refund" in r.json() for r in responses) == 1
    assert len(list(db.scalars(select(Payment).where(Payment.kind == "Refund")))) == 1


def test_zero_rate_and_new_booking_for_returning_guest(browser):
    c = browser("desk")
    manager = browser("manager")
    manager.put(
        "/api/types/1",
        json=dict(name="Complimentary", description="Pilot", rate="0", capacity=2),
    ).raise_for_status()
    a = confirm(c, type_id=1)
    assert view(c, a).json()["total"] == "0.000"
    b = confirm(c, type_id=1, guest_id=1, verified=True)
    assert len(c.get("/api/guests/1").json()["reservations"]) == 2
    assert (
        view(browser(), dict(reference=b["reference"], code=a["code"])).status_code
        == 403
    )
    assert cancel(c, b).json()["refund"] == "0.000"


def test_recovery_after_refund_interruption(browser, db, monkeypatch, app):
    from src.backend import payments

    c = browser()
    access = confirm(c)
    settle = payments.settle

    def interrupt(*args):
        raise RuntimeError("after durable intent")

    monkeypatch.setattr(payments, "settle", interrupt)
    assert cancel(c, access).status_code == 503
    assert view(c, access).json()["status"] == "Cancelled"
    assert (
        db.scalar(select(Payment.status).where(Payment.kind == "Refund")) == "Pending"
    )
    settle(app.state)
    settle(app.state)
    assert list(db.scalars(select(Payment.status).where(Payment.kind == "Refund"))) == [
        "Refunded"
    ]


def test_checked_in_is_not_no_show(browser, db, clock):
    c = browser()
    a = confirm(c)
    r = db.scalar(select(Reservation))
    r.status = "CheckedIn"
    db.commit()
    clock[0] = no_show_at(date(2030, 6, 10))
    assert view(c, a).json()["status"] == "CheckedIn"
    assert cancel(c, a).status_code == 409
