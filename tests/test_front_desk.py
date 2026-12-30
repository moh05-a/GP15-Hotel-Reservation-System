from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from src.backend import front_desk
from src.backend.auth import StaffUser
from src.backend.billing import Folio, FolioCharge
from src.backend.core import ZONE, AuditEvent
from src.backend.inventory import Reservation, Room, RoomHistory, Stay

URL = "/api/front-desk"
# The shared clock starts on 1 June 2030 at 10:00, so DEMO-TODAY arrives on 1 June.


def move(clock, day, hour, minute=0):
    clock[0] = int(datetime(2030, 6, day, hour, minute, tzinfo=ZONE).timestamp())


def booking(db, reference):
    return db.scalar(select(Reservation).where(Reservation.reference == reference))


def room(db, number):
    return db.scalar(select(Room).where(Room.number == number))


def arrive(c, db, reference="DEMO-TODAY", number="101", verified=True):
    return c.post(
        f"{URL}/reservations/{booking(db, reference).id}/check-in",
        json={"room_id": room(db, number).id, "verified": verified},
    )


def leave(c, stay, **extra):
    total = c.get(f"{URL}/stays/{stay}").json()["checkout"]["total"]
    return c.post(
        f"{URL}/stays/{stay}/check-out", json={"expected_total": total, **extra}
    )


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
    out = c.post(f"{URL}/stays/{departing}/check-out", json={"expected_total": 80000})
    assert out.status_code == code
    db.expire_all()
    assert booking(db, "DEMO-TODAY").status == "Confirmed"


def test_check_in_records_everything(desk, db, clock):
    r = arrive(desk, db)
    assert r.status_code == 200
    s = db.get(Stay, r.json()["id"])
    clerk = db.scalar(select(StaffUser).where(StaffUser.username == "desk"))
    assert (s.verified_by, s.identity_verified, s.checked_in_at) == (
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
    assert desk.post(url, json={"room_id": room(db, "101").id}).status_code == 422
    assert desk.post(url, json={"verified": True}).status_code == 422
    r = desk.post(url, json={"verified": False})  # a refusal needs no room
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
    room(db, "101").is_active = False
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
    db.commit()
    target = room(db, "101").id
    urls = [
        f"{URL}/reservations/{booking(db, x).id}/check-in"
        for x in ("DEMO-TODAY", "DEMO-YESTERDAY")
    ]
    db.rollback()
    clients = [browser("desk"), browser("desk")]
    with ThreadPoolExecutor(2) as pool:
        codes = pool.map(
            lambda p: p[0].post(p[1], json={"room_id": target, "verified": True}),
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
            verified_by=first.verified_by,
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
    past = db.scalar(select(RoomHistory))
    assert (past.actor_type, past.staff_id) == ("SYSTEM", None)
    assert (past.before["cleaning"], past.after["cleaning"]) == ("Inspected", "Dirty")
    assert db.scalar(select(AuditEvent).where(AuditEvent.action == "stay.check_out"))
    # The room is free, but it stays blocked until it is cleaned and inspected.
    assert not front_desk.active_stay(db, room(db, "101"))
    blocked = front_desk.room_problem(db, room(db, "101"), room(db, "101").room_type_id)
    assert blocked == "Not ready (Dirty)"
    again = desk.post(f"{URL}/stays/{stay}/check-out", json={"expected_total": 80000})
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
    seen = c.get(f"{URL}/stays/{stay}").json()["checkout"]["total"]
    move(clock, 3, 14, 1)
    r = c.post(f"{URL}/stays/{stay}/check-out", json={"expected_total": seen})
    assert r.status_code == 409 and "changed" in r.json()["detail"]


def test_today_and_unknown_records(desk, db):
    day = desk.get(f"{URL}/today").json()
    # Yesterday's arrival is past its noon deadline.
    assert [x["reference"] for x in day["arrivals"]] == ["DEMO-TODAY", "DEMO-SUITE"]
    assert [x["room"] for x in day["stays"]] == ["105"]
    assert desk.get(f"{URL}/arrivals/NOPE").status_code == 404
    assert desk.get(f"{URL}/stays/999").status_code == 404
    url = f"{URL}/reservations/999/check-in"
    assert desk.post(url, json={"room_id": 1, "verified": True}).status_code == 404
