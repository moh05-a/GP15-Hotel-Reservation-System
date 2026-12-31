from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.backend import expanded_demo
from src.backend.billing import Folio, Invoice, net_paid
from src.backend.demo import add_bookings
from src.backend.housekeeping import shortages
from src.backend.inventory import Guest, Reservation, Room, RoomType, Stay
from src.backend.main import make_app


def test_separate_demo(tmp_path, clock):
    path = tmp_path / "expanded.sqlite"
    expanded_demo.create(path, lambda: clock[0])
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        expanded_demo.create(path)
    assert path.read_bytes() == original
    engine = make_app(path).state.engine
    with Session(engine, info={"clock": lambda: clock[0]}) as db:
        for model, count in [
            (Guest, 30),
            (Room, 50),
            (RoomType, 6),
            (Reservation, 55),
            (Stay, 31),
            (Invoice, 18),
        ]:
            assert db.scalar(select(func.count()).select_from(model)) == count
        assert not shortages(db)
        for f, r in db.execute(
            select(Folio, Reservation)
            .join(Stay, Stay.id == Folio.stay_id)
            .join(Reservation, Reservation.id == Stay.reservation_id)
            .where(Folio.status == "Closed")
        ):
            assert f.total == net_paid(db, r)
    engine.dispose()


def test_early_switch_only_changes_arrival_morning(db, browser, monkeypatch):
    add_bookings(db)
    db.commit()
    c = browser("desk")
    path = "/api/front-desk/arrivals/DEMO-TODAY"
    monkeypatch.delenv("HOTEL_DEMO_EARLY_CHECKIN", raising=False)
    assert "14:00" in c.get(path).json()["problem"]
    monkeypatch.setenv("HOTEL_DEMO_EARLY_CHECKIN", "1")
    r = c.get(path).json()
    assert not r["problem"]
    assert c.get("/api/front-desk/arrivals/DEMO-NOSHOW").json()["problem"]
    booking = db.get(Reservation, r["id"])
    booking.arrival += timedelta(days=1)
    db.commit()
    assert c.get(path).json()["problem"]
    booking.arrival -= timedelta(days=1)
    db.commit()
    url = f"/api/front-desk/reservations/{booking.id}/check-in"
    data = {
        "version": booking.version,
        "verified": True,
        "room_id": r["rooms"][0]["id"],
    }
    assert c.post(url, json=data | {"verified": False}).status_code == 409
    assert c.post(url, json=data | {"room_id": r["rooms"][-1]["id"]}).status_code == 409
    assert c.post(url, json=data).status_code == 200


def test_recover_charge_receipt_and_intentional_repeat(db, browser):
    add_bookings(db)
    db.commit()
    desk = browser("desk")
    path = "/api/billing/bookings/DEMO-DEPARTING"
    before = desk.get(path).json()["folio"]
    url = f"/api/billing/folios/{before['id']}/charges"
    charge = {
        "request_id": "lost-response",
        "kind": "Extra",
        "description": "Coffee",
        "unit_price": "1.250",
        "quantity": 2,
    }
    desk.post(url, json=charge)  # discard the response
    saved = desk.get(path).json()["folio"]
    assert [x.get("request_id") for x in saved["lines"]].count("lost-response") == 1
    assert desk.post(url, json=charge).json()["folio"] == saved
    new = desk.post(url, json=charge | {"request_id": "next-coffee"}).json()["folio"]
    assert new["subtotal"] == before["subtotal"] + 5000
    assert len(new["lines"]) == len(before["lines"]) + 2
    assert new["paid"] == before["paid"]
    assert new["balance"] == new["subtotal"] + new["tax"] - new["paid"]
    assert browser().get(path).status_code == 401
    d = (
        browser("manager")
        .get("/api/dashboard/metrics?start_date=2030-05-30&end_date=2030-06-02")
        .json()
    )
    assert sum(Decimal(x["revenue"]) for x in d["trend"]) == Decimal(
        d["recognized_revenue"]
    )


def test_reception_receipts_survive_reload_without_changing_invoice(db, browser):
    add_bookings(db)
    db.commit()
    c = browser("desk")
    url = "/api/billing/bookings/DEMO-DEPARTING"
    key = c.get(url).json()["folio"]["id"]
    prefix = f"/api/billing/folios/{key}"
    payment = {"attempt_id": "receipt-payment", "amount": "1.250", "mode": "approve"}
    c.post(prefix + "/payments", json=payment)
    c.post(prefix + "/payments", json=payment)
    issue = {"request_id": "receipt-invoice"}
    c.post(prefix + "/invoices", json=issue)
    c.post(prefix + "/invoices", json=issue)
    account = c.get(url).json()
    matches = [
        p for p in account["payments"] if p.get("attempt_id") == payment["attempt_id"]
    ]
    assert len(matches) == 1 and matches[0]["status"] == "Successful"
    assert account["paid"] == 81250
    invoices = account["folio"]["invoices"]
    assert len(invoices) == 1 and invoices[0]["request_id"] == issue["request_id"]
    snapshot = c.get(f"/api/billing/invoices/{invoices[0]['id']}").json()
    assert snapshot["paid"] == 81250 and "request_id" not in snapshot
    assert all("request_id" not in line for line in snapshot["lines"])
    assert browser("house").get(url).status_code == 403


def test_early_switch_does_not_move_no_show_deadline(db, browser, monkeypatch):
    add_bookings(db)
    db.commit()
    c = browser("desk")
    monkeypatch.setenv("HOTEL_DEMO_EARLY_CHECKIN", "0")
    assert "14:00" in c.get("/api/front-desk/arrivals/DEMO-TODAY").json()["problem"]
    monkeypatch.setenv("HOTEL_DEMO_EARLY_CHECKIN", "1")
    r = db.scalar(select(Reservation).where(Reservation.reference == "DEMO-TODAY"))
    r.arrival -= timedelta(days=2)
    db.commit()
    assert "no-show" in c.get("/api/front-desk/arrivals/DEMO-TODAY").json()["problem"]
