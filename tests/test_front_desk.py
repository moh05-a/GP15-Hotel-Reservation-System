import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from src.backend import billing, front_desk
from src.backend.auth import StaffUser
from src.backend.billing import Folio, FolioCharge
from src.backend.core import ZONE, AuditEvent
from src.backend.demo import add_bookings
from src.backend.housekeeping import is_occupied
from src.backend.inventory import Guest, Reservation, Room, RoomStatusHistory, Stay

URL = "/api/front-desk"
SEEN = {"expected_total": 80000, "expected_balance": 12800}  # 16% tax still due
# The shared clock starts on 1 June 2030 at 10:00, so DEMO-TODAY arrives on 1 June.


def move(clock, day, hour, minute=0):
    clock[0] = int(datetime(2030, 6, day, hour, minute, tzinfo=ZONE).timestamp())


def booking(db, reference):
    return db.scalar(select(Reservation).where(Reservation.reference == reference))


def room(db, number):
    return db.scalar(select(Room).where(Room.number == number))


def arrive(c, db, reference="DEMO-TODAY", number="101", version=None):
    db.expire_all()
    r = booking(db, reference)
    reply = c.post(
        f"{URL}/reservations/{r.id}/check-in",
        json={
            "room_id": room(db, number).id,
            "verified": True,
            "version": version or r.version,
        },
    )
    db.expire_all()
    return reply


def leave(c, stay, **extra):
    seen = c.get(f"{URL}/stays/{stay}").json()["checkout"]
    body = {"expected_total": seen["total"], "expected_balance": seen["balance"]}
    return c.post(f"{URL}/stays/{stay}/check-out", json=body | extra)


@pytest.fixture(autouse=True)
def bookings(db, monkeypatch):
    monkeypatch.setattr(billing, "TAX", Decimal(16))
    add_bookings(db)
    db.commit()


@pytest.fixture
def desk(browser, clock):
    move(clock, 1, 14)
    return browser("desk")


@pytest.fixture
def stay(desk, db):
    return arrive(desk, db).json()["id"]


@pytest.mark.parametrize("role,code", [(None, 401), ("manager", 403), ("house", 403)])
def test_only_reception(browser, db, clock, role, code):
    move(clock, 1, 14)
    c = browser(role)
    assert c.get(f"{URL}/today").status_code == code
    assert c.get(f"{URL}/arrivals/DEMO-TODAY").status_code == code
    assert arrive(c, db).status_code == code
    departing = db.scalar(select(Stay.id))
    assert c.get(f"{URL}/stays/{departing}").status_code == code
    out = c.post(f"{URL}/stays/{departing}/check-out", json=SEEN)
    assert out.status_code == code
    db.expire_all()
    assert booking(db, "DEMO-TODAY").status == "Confirmed"


def test_check_in_records_everything(desk, db, clock):
    r = arrive(desk, db)
    assert r.status_code == 200
    s = db.get(Stay, r.json()["id"])
    clerk = db.scalar(select(StaffUser).where(StaffUser.username == "desk"))
    assert (s.staff_id, s.identity_verified, s.checked_in_at) == (
        clerk.id,
        True,
        clock[0],
    )
    assert booking(db, "DEMO-TODAY").status == "CheckedIn"
    # Two nights at 40.000 JOD, one line per night.
    folio = r.json()["folio"]
    assert folio["status"] == "Open" and folio["subtotal"] == 80000
    assert [x["date"] for x in folio["lines"]] == ["2030-06-01", "2030-06-02"]
    event = db.scalar(select(AuditEvent).where(AuditEvent.action == "stay.check_in"))
    assert event.staff_id == clerk.id and event.target_id == str(s.id)


def test_identity_is_required(desk, db):
    before = db.scalar(select(func.count()).select_from(Stay))
    url = f"{URL}/reservations/{booking(db, 'DEMO-TODAY').id}/check-in"
    seen = {"version": booking(db, "DEMO-TODAY").version}
    missing = desk.post(url, json=seen | {"room_id": room(db, "101").id})
    assert missing.status_code == 422
    assert desk.post(url, json=seen | {"verified": True}).status_code == 422
    r = desk.post(url, json=seen | {"verified": False})  # a refusal needs no room
    assert r.status_code == 409 and "ID" in r.json()["detail"]
    db.expire_all()
    assert booking(db, "DEMO-TODAY").status == "Confirmed"
    assert db.scalar(select(func.count()).select_from(Stay)) == before
    event = db.scalar(
        select(AuditEvent).where(AuditEvent.action == "stay.identity_rejected")
    )
    assert event.outcome == "REJECTED" and event.staff_id


@pytest.mark.parametrize(
    "number,reason",
    [
        ("201", "reserved room type"),
        ("103", "Not ready (Clean)"),
        ("104", "Out of order"),
        ("105", "Occupied"),
    ],
)
def test_unsuitable_rooms(desk, db, number, reason):
    r = arrive(desk, db, number=number)
    assert r.status_code == 409 and reason in r.json()["detail"]
    db.expire_all()
    assert booking(db, "DEMO-TODAY").status == "Confirmed"


def test_inactive_and_dirty_rooms(desk, db):
    room(db, "101").active = False
    room(db, "102").cleaning = "Dirty"
    db.commit()
    assert "Inactive" in arrive(desk, db, number="101").json()["detail"]
    assert "Dirty" in arrive(desk, db, number="102").json()["detail"]
    options = desk.get(f"{URL}/arrivals/demo-today").json()["rooms"]
    assert len(options) == 5 and all(x["problem"] for x in options)


@pytest.mark.parametrize(
    "day,hour,minute,code",
    [(1, 13, 59, 409), (1, 14, 0, 200), (2, 11, 59, 200), (2, 12, 0, 409)],
)
def test_arrival_window(browser, db, clock, day, hour, minute, code):
    move(clock, day, hour, minute)
    assert arrive(browser("desk"), db).status_code == code


def test_no_show_and_repeat_arrival(desk, db):
    r = arrive(desk, db, "DEMO-NOSHOW")
    assert r.status_code == 409 and "NoShow" in r.json()["detail"]
    assert arrive(desk, db).status_code == 200
    assert arrive(desk, db, number="102").status_code == 409
    made = select(func.count()).where(
        Stay.reservation_id == booking(db, "DEMO-TODAY").id
    )
    assert db.scalar(made) == 1


def test_one_winner_for_a_room(browser, db, clock):
    move(clock, 1, 14)
    rival = booking(db, "DEMO-YESTERDAY")
    rival.arrival += timedelta(days=1)
    rival.departure += timedelta(days=1)
    booking(db, "DEMO-TODAY").contact = "new@example.com"  # bump the version too
    db.commit()
    target = room(db, "101").id
    urls = [
        f"{URL}/reservations/{booking(db, x).id}/check-in"
        for x in ("DEMO-TODAY", "DEMO-YESTERDAY")
    ]
    versions = {booking(db, x).version for x in ("DEMO-TODAY", "DEMO-YESTERDAY")}
    body = {"room_id": target, "verified": True, "version": versions.pop()}
    assert not versions  # both bookings use the same version, so one body fits both
    db.rollback()
    clients = [browser("desk"), browser("desk")]
    with ThreadPoolExecutor(2) as pool:
        codes = pool.map(
            lambda p: p[0].post(p[1], json=body),
            zip(clients, urls),
        )
        assert sorted(x.status_code for x in codes) == [200, 409]
    held = select(func.count()).where(Stay.room_id == target, Stay.status == "CheckedIn")
    assert db.scalar(held) == 1


def test_database_blocks_double_assignment(desk, db, stay):
    first = db.get(Stay, stay)
    db.add(
        Stay(
            reservation_id=booking(db, "DEMO-SUITE").id,
            room_id=first.room_id,
            staff_id=first.staff_id,
            identity_verified=True,
            checked_in_at=first.checked_in_at,
            status="CheckedIn",
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_checkout_updates_everything(browser, db, clock, stay):
    move(clock, 3, 12)
    desk = browser("desk")  # sessions last eight hours
    r = leave(desk, stay)
    assert r.status_code == 200
    s = db.get(Stay, stay)
    assert (s.status, s.checked_out_at) == ("CheckedOut", clock[0])
    assert booking(db, "DEMO-TODAY").status == "CheckedOut"
    folio = db.scalar(select(Folio).where(Folio.stay_id == stay))
    assert folio.status == "Closed" and r.json()["folio"]["subtotal"] == 80000
    assert room(db, "101").cleaning == "Dirty"
    past = db.scalar(
        select(RoomStatusHistory).order_by(RoomStatusHistory.id.desc())
    )
    before, after = json.loads(past.before), json.loads(past.after)
    assert (past.actor_type, past.staff_id) == ("SYSTEM", None)
    assert (before["cleaning"], after["cleaning"]) == ("Inspected", "Dirty")
    assert db.scalar(select(AuditEvent).where(AuditEvent.action == "stay.check_out"))
    # The room is free, but it stays blocked until it is cleaned and inspected.
    assert not is_occupied(db, room(db, "101"))
    blocked = front_desk.room_problem(db, room(db, "101"), room(db, "101").type_id)
    assert blocked == "Not ready (Dirty)"
    again = desk.post(f"{URL}/stays/{stay}/check-out", json=SEEN)
    assert again.status_code == 409


def test_failed_checkout_changes_nothing(browser, db, clock, stay, monkeypatch):
    move(clock, 3, 15)
    desk = browser("desk")

    def broken(*_):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(front_desk, "release_room", broken)
    assert leave(desk, stay).status_code == 503
    db.expire_all()
    folio = db.scalar(select(Folio).where(Folio.stay_id == stay))
    charges = select(func.count()).where(FolioCharge.folio_id == folio.id)
    assert db.get(Stay, stay).status == "CheckedIn"
    assert booking(db, "DEMO-TODAY").status == "CheckedIn"
    assert folio.status == "Open" and db.scalar(charges) == 2
    assert room(db, "101").cleaning == "Inspected"
    monkeypatch.undo()
    assert leave(desk, stay).status_code == 200


def test_failed_check_in_changes_nothing(desk, db, monkeypatch):
    def broken(*_):
        raise RuntimeError("simulated failure")

    before = db.scalar(select(func.count()).select_from(Stay))
    monkeypatch.setattr(front_desk, "open_folio", broken)
    assert arrive(desk, db).status_code == 503
    db.expire_all()
    assert booking(db, "DEMO-TODAY").status == "Confirmed"
    assert db.scalar(select(func.count()).select_from(Stay)) == before


@pytest.mark.parametrize(
    "day,hour,minute,timing,total",
    [
        (3, 12, 0, "On time", 80000),
        (3, 14, 0, "On time", 80000),
        (3, 14, 1, "Late", 100000),
        (4, 11, 0, "Late", 120000),
        (4, 15, 0, "Late", 140000),
    ],
)
def test_departure_policy(browser, clock, stay, day, hour, minute, timing, total):
    move(clock, day, hour, minute)
    c = browser("desk")
    assert c.get(f"{URL}/stays/{stay}").json()["checkout"]["timing"] == timing
    r = leave(c, stay)
    assert r.status_code == 200 and r.json()["folio"]["subtotal"] == total


def test_early_departure_needs_confirmation(desk, clock, stay):
    move(clock, 1, 20)
    r = leave(desk, stay)
    assert r.status_code == 409 and "early" in r.json()["detail"]
    r = leave(desk, stay, early_confirmed=True)
    assert r.status_code == 200 and r.json()["folio"]["subtotal"] == 80000


def test_new_charge_must_be_reviewed(browser, clock, stay):
    move(clock, 3, 14)
    c = browser("desk")
    seen = c.get(f"{URL}/stays/{stay}").json()["checkout"]
    body = {"expected_total": seen["total"], "expected_balance": seen["balance"]}
    move(clock, 3, 14, 1)
    r = c.post(f"{URL}/stays/{stay}/check-out", json=body)
    assert r.status_code == 409 and "changed" in r.json()["detail"]


def test_today_and_unknown_records(desk, db):
    day = desk.get(f"{URL}/today").json()
    # Yesterday's arrival is past its noon deadline.
    assert [x["reference"] for x in day["arrivals"]] == ["DEMO-TODAY", "DEMO-SUITE"]
    assert [x["room"] for x in day["stays"]] == ["105"]
    assert desk.get(f"{URL}/arrivals/NOPE").status_code == 404
    assert desk.get(f"{URL}/stays/999").status_code == 404
    url = f"{URL}/reservations/999/check-in"
    body = {"room_id": 1, "verified": True, "version": 1}
    assert desk.post(url, json=body).status_code == 404


def test_one_stay_for_a_booking(browser, db, clock):
    move(clock, 1, 14)
    r = booking(db, "DEMO-TODAY")
    url = f"{URL}/reservations/{r.id}/check-in"
    bodies = [
        {"room_id": room(db, n).id, "verified": True, "version": r.version}
        for n in ("101", "102")
    ]
    clients = [browser("desk"), browser("desk")]
    with ThreadPoolExecutor(2) as pool:
        codes = pool.map(lambda p: p[0].post(url, json=p[1]), zip(clients, bodies))
        assert sorted(x.status_code for x in codes) == [200, 409]
    made = db.scalars(select(Stay.id).where(Stay.reservation_id == r.id)).all()
    folios = db.scalar(select(func.count()).where(Folio.stay_id.in_(made)))
    assert len(made) == 1 and folios == 1


def test_changed_booking_needs_a_new_id_check(desk, db):
    """The booking is linked to another guest while the first name is on the screen."""
    seen = desk.get(f"{URL}/arrivals/DEMO-TODAY").json()
    other = Guest(name="Other Person", phone="0791111111", email="o@example.org")
    db.add(other)
    db.flush()
    booking(db, "DEMO-TODAY").guest_id = other.id
    db.commit()
    before = db.scalar(select(func.count()).select_from(Stay))
    r = arrive(desk, db, version=seen["version"])
    assert r.status_code == 409 and "Check the ID again" in r.json()["detail"]
    url = f"{URL}/reservations/{seen['id']}/check-in"
    refused = desk.post(url, json={"verified": False, "version": seen["version"]})
    assert refused.status_code == 409 and "changed" in refused.json()["detail"]
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Stay)) == before
    assert booking(db, "DEMO-TODAY").status == "Confirmed"
    fresh = desk.get(f"{URL}/arrivals/DEMO-TODAY").json()
    assert fresh["guest"] == "Other Person"
    assert arrive(desk, db, version=fresh["version"]).status_code == 200


def suites(c, day):
    params = dict(
        arrival=f"2030-06-{day:02}", departure=f"2030-06-{day + 1:02}", party=4
    )
    found = c.get("/api/availability", params=params).json()
    return sum(x["remaining"] for x in found)


def test_overdue_guest_keeps_the_room(browser, db, clock):
    """The hotel has one suite. DEMO-SUITE is booked for the night of 1 June."""
    move(clock, 1, 14)
    key = arrive(browser("desk"), db, "DEMO-SUITE", "301").json()["id"]
    guest = browser()
    assert suites(guest, 2) == 1
    move(clock, 2, 11, 59)  # normal turnover: tonight can still be sold
    assert suites(guest, 2) == 1
    assert not browser("desk").get(f"{URL}/today").json()["stays"][-1]["overdue"]
    move(clock, 2, 12)
    assert suites(guest, 2) == 0 and suites(guest, 3) == 1
    assert browser("desk").get(f"{URL}/today").json()["stays"][-1]["overdue"]
    move(clock, 3, 9)  # after midnight the guest is still in the room
    assert suites(guest, 3) == 0 and suites(guest, 4) == 1
    assert leave(browser("desk"), key).status_code == 200
    assert suites(guest, 3) == 1


def test_overdue_guest_blocks_a_new_hold(browser, db, clock):
    from tests.test_booking import payload

    move(clock, 1, 14)
    arrive(browser("desk"), db, "DEMO-SUITE", "301")
    move(clock, 2, 15)
    tonight = payload(arrival="2030-06-02", departure="2030-06-04")
    r = browser().post("/api/holds", json=tonight)
    assert r.status_code == 409 and "Sold out" in r.json()["detail"]
    tomorrow = payload(arrival="2030-06-03", departure="2030-06-04")
    assert browser().post("/api/holds", json=tomorrow).status_code == 200


def test_zero_late_fee(browser, clock, stay, monkeypatch):
    monkeypatch.setattr(front_desk, "LATE_PERCENT", 0)
    move(clock, 3, 14, 1)
    seen = browser("desk").get(f"{URL}/stays/{stay}").json()["checkout"]
    assert seen["charges"] == [] and "No late fee" in seen["note"]


@pytest.mark.parametrize("text", ["-50", "101", "abc", "", "1.5"])
def test_wrong_settings_are_refused(monkeypatch, text):
    monkeypatch.setenv("HOTEL_LATE_FEE_PERCENT", text)
    with pytest.raises(ValueError, match="HOTEL_LATE_FEE_PERCENT"):
        front_desk.setting("HOTEL_LATE_FEE_PERCENT", "50", 100)


def test_missing_folio_is_reported(desk, db, stay):
    folio = db.scalar(select(Folio).where(Folio.stay_id == stay))
    for line in db.scalars(select(FolioCharge).where(FolioCharge.folio_id == folio.id)):
        db.delete(line)
    db.flush()
    db.delete(folio)
    db.commit()
    assert desk.get(f"{URL}/stays/{stay}").status_code == 409
    r = desk.post(f"{URL}/stays/{stay}/check-out", json=SEEN)
    assert r.status_code == 409 and "manager" in r.json()["detail"]
    db.expire_all()
    assert db.get(Stay, stay).status == "CheckedIn"
