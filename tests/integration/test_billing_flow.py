"""The Terrace Twin example from the team review: 52.500 JOD a night, tax 16%."""

from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from src.backend import billing
from src.backend.core import ZONE
from src.backend.inventory import Room
from src.backend.payments import PaymentTransaction
from tests.test_booking import confirm

JUNE = "2030-06-"


@pytest.fixture(autouse=True)
def tax(monkeypatch):
    monkeypatch.setattr(billing, "TAX", Decimal(16))


def look(c, pair):
    return c.post("/api/bookings/view", json=pair).json()


def change(c, pair, departure, mode, key):
    body = dict(
        version=look(c, pair)["version"],
        arrival=JUNE + "10",
        departure=JUNE + departure,
        party=2,
        contact="guest@example.org",
        mode=mode,
        request_id=key,
    )
    return c.post("/api/bookings/change", json=pair | body).json()


def bill(c, pair):
    return c.get(f"/api/billing/bookings/{pair['reference']}").json()


def check_in(browser, db, clock, pair):
    room = db.scalar(select(Room).where(Room.number == "201"))
    room.cleaning = "Inspected"
    db.commit()
    clock[0] = int(datetime(2030, 6, 10, 14, tzinfo=ZONE).timestamp())
    desk = browser("desk")
    found = desk.get(f"/api/front-desk/arrivals/{pair['reference']}").json()
    body = dict(room_id=room.id, verified=True, version=found["version"])
    url = f"/api/front-desk/reservations/{found['id']}/check-in"
    assert desk.post(url, json=body).status_code == 200
    return desk


def test_longer_stay(browser, db, clock):
    guest = browser()
    pair = confirm(guest, type_id=2)  # two nights, 105.000 paid
    change(guest, pair, "13", "approve", "longer-01")
    desk = check_in(browser, db, clock, pair)
    seen = bill(desk, pair)
    assert (seen["folio"]["subtotal"], seen["paid"]) == (157500, 157500)
    folio = f"/api/billing/folios/{seen['folio']['id']}"
    line = dict(
        description="Laundry", quantity=1, unit_price="2.5", request_id="laundry-1"
    )
    total = desk.post(folio + "/charges", json=line).json()["folio"]
    assert (total["tax"], total["total"], total["balance"]) == (25600, 185600, 28100)
    pay = dict(amount="28.100", mode="approve", attempt_id="collect-01")
    assert desk.post(folio + "/payments", json=pay).json()["folio"]["balance"] == 0
    debits = [(p["kind"], p["amount"]) for p in bill(desk, pair)["payments"]]
    assert debits == [("Booking", 105000), ("Additional", 52500), ("Additional", 28100)]


def test_shorter_again_then_cancelled(browser, db):
    guest, desk = browser(), browser("desk")
    pair = confirm(guest, type_id=2)
    change(guest, pair, "13", "approve", "longer-01")
    change(guest, pair, "12", None, "shorter-01")
    assert bill(desk, pair)["paid"] == 105000
    body = dict(version=look(guest, pair)["version"], request_id="cancel-01")
    assert guest.post("/api/bookings/cancel", json=pair | body).is_success
    seen = bill(desk, pair)
    assert seen["paid"] == 0 and seen["folio"] is None
    back = sum(p["amount"] for p in seen["payments"] if p["status"] == "Refunded")
    assert back == 157500


def test_uncertain_date_change_goes_back(browser, db):
    """The dates were not changed, so a payment found later must be returned."""
    guest, desk = browser(), browser("desk")
    pair = confirm(guest, type_id=2)
    reply = change(guest, pair, "13", "uncertain", "longer-01")
    assert reply["payment"] == "NeedsReconciliation"
    waiting = desk.get("/api/billing").json()["review"][0]
    url = f"/api/billing/payments/{waiting['id']}/resolve"
    assert desk.post(url, json={"settled": True}).json()["paid"] == 105000
    assert look(guest, pair)["departure"] == JUNE + "12"
    last = db.scalar(select(PaymentTransaction).order_by(PaymentTransaction.id.desc()))
    assert (last.kind, last.original_id) == ("Reversal", waiting["id"])
