import json
from datetime import datetime

from sqlalchemy import select

from src.backend.core import ZONE, AuditEvent
from src.backend.inventory import Reservation, Room, RoomStatusHistory
from tests.test_booking import confirm, payload

SUITE = 6  # room 301, the only Panorama Suite


def move(clock, day, hour):
    clock[0] = int(datetime(2030, 6, day, hour, tzinfo=ZONE).timestamp())


def room(db):
    db.expire_all()
    r = db.get(Room, SUITE)
    return r.cleaning, r.operational


def checkouts(db):
    """SYSTEM history rows and receptionist audit events written by check-out."""
    db.expire_all()
    rows = db.scalars(
        select(RoomStatusHistory).where(RoomStatusHistory.room_id == SUITE)
    )
    system = [h for h in rows if json.loads(h.after).get("event") == "AUTO_CHECKOUT"]
    audits = db.scalars(select(AuditEvent).where(AuditEvent.action == "stay.check_out"))
    return system, list(audits)


def test_room_through_a_whole_stay(browser, db, clock):
    pair = confirm(browser())  # suite, 10 to 12 June, paid by the guest
    move(clock, 10, 14)
    desk, house = browser("desk"), browser("house")
    url = f"/api/housekeeping/{SUITE}"

    def arrival():
        return desk.get(f"/api/front-desk/arrivals/{pair['reference']}").json()

    def check_in():
        found = arrival()
        return desk.post(
            f"/api/front-desk/reservations/{found['id']}/check-in",
            json={"room_id": SUITE, "verified": True, "version": found["version"]},
        )

    def clean(value):
        return house.put(f"{url}/cleaning", json={"cleaning": value})

    # The list and the check-in itself use the same rule.
    assert arrival()["rooms"][0]["problem"] == "Not ready (Clean)"
    assert check_in().status_code == 409
    assert clean("Inspected").status_code == 200
    assert arrival()["rooms"][0]["problem"] is None
    stay = check_in()
    assert stay.status_code == 200
    stay = stay.json()

    # An occupied room is protected from housekeeping changes.
    block = {"operational": "OutOfOrder", "reason": "Leak"}
    assert clean("Dirty").status_code == 400
    assert house.put(f"{url}/operation", json=block).status_code == 400
    assert room(db) == ("Inspected", "InService")

    move(clock, 12, 11)
    desk, house = browser("desk"), browser("house")
    out = f"/api/front-desk/stays/{stay['id']}"
    due = desk.get(out).json()["checkout"]
    seen = {"expected_total": 178000, "expected_balance": due["balance"]}
    # A refused check-out leaves the room, history and audit unchanged.
    wrong = desk.post(f"{out}/check-out", json=seen | {"expected_total": 1})
    assert wrong.status_code == 409
    assert room(db) == ("Inspected", "InService") and checkouts(db) == ([], [])

    done = desk.post(f"{out}/check-out", json=seen)
    assert done.status_code == 200
    assert room(db) == ("Dirty", "InService")
    system, audits = checkouts(db)
    assert len(system) == len(audits) == 1
    assert (system[0].actor_type, system[0].staff_id) == ("SYSTEM", None)
    assert audits[0].staff_id

    assert clean("Clean").status_code == 200
    assert clean("Inspected").json()["problem"] is None


def test_blocked_room_with_a_paid_booking(browser, db):
    pair = confirm(browser())
    house = browser("house")
    block = {"operational": "OutOfOrder", "reason": "Water leak"}
    url = f"/api/housekeeping/{SUITE}/operation"
    assert house.put(url, json=block).status_code == 200
    assert house.get("/api/housekeeping").json()["shortages"] == ["Panorama Suite"]
    # The booking is kept, and the type cannot be sold again.
    booked = select(Reservation).where(Reservation.reference == pair["reference"])
    assert db.scalar(booked).status == "Confirmed"
    assert browser().post("/api/holds", json=payload()).status_code == 409
    assert house.put(url, json={"operational": "InService"}).status_code == 200
    assert house.get("/api/housekeeping").json()["shortages"] == []
    assert room(db) == ("Dirty", "InService")
