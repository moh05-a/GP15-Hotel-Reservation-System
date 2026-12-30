from datetime import datetime

from sqlalchemy import select

from src.backend.core import ZONE
from src.backend.inventory import Room
from tests.test_booking import confirm


def test_booked_guest_arrives_and_leaves(browser, db, clock):
    """Search, hold and payment by the guest, then arrival and departure at the desk."""
    guest = browser()
    pair = confirm(guest)  # suite, 10 to 12 June, two guests
    room = db.scalar(select(Room).where(Room.number == "301"))
    room.cleaning = "Inspected"
    db.commit()

    clock[0] = int(datetime(2030, 6, 10, 14, tzinfo=ZONE).timestamp())
    desk = browser("desk")
    found = desk.get(f"/api/front-desk/arrivals/{pair['reference']}").json()
    assert (found["guests"], found["arrival"]) == (2, "2030-06-10")
    assert found["problem"] is None
    url = f"/api/front-desk/reservations/{found['id']}/check-in"
    body = {"room_id": room.id, "verified": True, "version": found["version"]}
    stay = desk.post(url, json=body).json()
    assert stay["room"] == "301" and stay["folio"]["subtotal"] == 178000
    # The guest can view the booking but can no longer change it.
    seen = guest.post("/api/bookings/view", json=pair).json()
    assert seen["status"] == "CheckedIn" and not seen["can_cancel"]

    clock[0] = int(datetime(2030, 6, 12, 11, tzinfo=ZONE).timestamp())
    desk = browser("desk")
    url = f"/api/front-desk/stays/{stay['id']}"
    seen = desk.get(url).json()["checkout"]
    body = {"expected_total": 178000, "expected_balance": seen["balance"]}
    out = desk.post(url + "/check-out", json=body)
    assert out.status_code == 200
    person = desk.post("/api/guests/search", json={"query": pair["reference"]}).json()
    record = desk.get(f"/api/guests/{person[0]['id']}").json()["reservations"][0]
    assert record["status"] == "CheckedOut" and record["stay"]["room_id"] == room.id
