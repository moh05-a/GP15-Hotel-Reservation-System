import json
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from src.backend.core import AuditEvent, today
from src.backend.housekeeping import after_checkout, assignment_problem
from src.backend.inventory import Guest, Reservation, Room, RoomStatusHistory, Stay

STATES = ["Dirty", "Clean", "Inspected"]
ALLOWED = {("Dirty", "Clean"), ("Clean", "Inspected"), ("Clean", "Dirty")}


def cleaning(c, value, room=1):
    return c.put(f"/api/housekeeping/{room}/cleaning", json={"cleaning": value})


def operation(c, value, room=1, **extra):
    return c.put(
        f"/api/housekeeping/{room}/operation", json={"operational": value, **extra}
    )


def set_room(db, room=1, **values):
    r = db.get(Room, room)
    for name, value in values.items():
        setattr(r, name, value)
    db.commit()


def rows(db, room=1):
    db.expire_all()
    return list(
        db.scalars(
            select(RoomStatusHistory)
            .where(RoomStatusHistory.room_id == room)
            .order_by(RoomStatusHistory.id)
        )
    )


def reserve(db, status="Confirmed", type_id=1):
    n = db.scalar(select(func.count()).select_from(Reservation))
    guest = Guest(name="Test Guest", email="t@example.com", phone="0790000000")
    db.add(guest)
    db.flush()
    r = Reservation(
        guest_id=guest.id,
        type_id=type_id,
        arrival=today(db),
        departure=today(db) + timedelta(days=2),
        party=1,
        contact="{}",
        status=status,
        owner="test",
        request_id=str(n),
        fingerprint="x",
        created_at=0,
        expires_at=300,
        reference=f"REF{n}",
        code_hash="x",
        quote=80000,
        rate=40000,
        total=80000,
    )
    db.add(r)
    db.flush()
    return r


def occupy(db, room=1):
    stay = Stay(
        reservation_id=reserve(db, "CheckedIn").id,
        room_id=room,
        staff_id=1,
        identity_verified=True,
        checked_in_at=0,
        status="CheckedIn",
    )
    db.add(stay)
    db.commit()
    return stay


def test_only_housekeeping_changes_rooms(browser, db):
    for name, code in [(None, 401), ("desk", 403), ("manager", 403)]:
        c = browser(name)
        assert c.get("/api/housekeeping").status_code == code
        assert cleaning(c, "Inspected").status_code == code
        assert operation(c, "OutOfOrder", reason="Leak").status_code == code
    assert len(rows(db)) == 1
    assert browser("desk").get("/api/housekeeping/1/history").status_code == 403
    assert browser("manager").get("/api/housekeeping/1/history").status_code == 200


@pytest.mark.parametrize("old", STATES)
@pytest.mark.parametrize("new", STATES)
def test_cleaning_transitions(browser, db, old, new):
    set_room(db, cleaning=old)
    res = cleaning(browser("house"), new)
    history = rows(db)
    if (old, new) in ALLOWED:
        assert res.status_code == 200
        assert db.get(Room, 1).cleaning == new
        last = history[-1]
        assert json.loads(last.before)["cleaning"] == old
        assert json.loads(last.after)["cleaning"] == new
        assert last.actor_type == "STAFF" and last.staff_id
        assert db.scalar(select(AuditEvent).where(AuditEvent.action == "room.cleaning"))
    else:
        assert res.status_code == 400
        assert db.get(Room, 1).cleaning == old
        assert len(history) == 1


def test_block_and_return(browser, db):
    c = browser("house")
    assert operation(c, "OutOfOrder").status_code == 400
    assert operation(c, "OutOfOrder", reason="   ").status_code == 400
    assert (
        operation(c, "OutOfOrder", reason="AC", expected_end="2030-05-31").status_code
        == 400
    )
    assert operation(c, "Broken", reason="AC").status_code == 422
    assert len(rows(db)) == 1

    r = operation(c, "OutOfOrder", reason="Broken AC", expected_end="2030-06-03").json()
    # Both conditions are kept independently.
    assert (r["cleaning"], r["operational"]) == ("Clean", "OutOfOrder")
    assert (r["reason"], r["expected_end"]) == ("Broken AC", "2030-06-03")
    assert r["problem"] == "Out of order"
    assert operation(c, "OutOfOrder", reason="Again").status_code == 400
    assert cleaning(c, "Inspected").status_code == 400

    r = operation(c, "InService").json()
    assert (r["cleaning"], r["operational"]) == ("Dirty", "InService")
    assert r["reason"] is None
    events = [json.loads(h.after).get("event") for h in rows(db)]
    assert events == [None, "ROOM_BLOCKED", "BLOCK_CLEARED"]


def test_block_never_expires_by_itself(browser, clock):
    operation(browser("house"), "OutOfOrder", reason="AC", expected_end="2030-06-02")
    clock[0] += 5 * 86400
    room = browser("house").get("/api/housekeeping").json()["rooms"][0]
    assert room["operational"] == "OutOfOrder"


def test_occupied_inactive_and_unknown_rooms(browser, db):
    c = browser("house")
    occupy(db)
    set_room(db, 2, active=False)
    for room in [1, 2]:
        assert cleaning(c, "Inspected", room).status_code == 400
        assert operation(c, "OutOfOrder", room, reason="Leak").status_code == 400
        assert len(rows(db, room)) == 1
    assert cleaning(c, "Inspected", 99).status_code == 404
    first = c.get("/api/housekeeping").json()["rooms"][0]
    assert first["occupied"] and first["cleaning"] == "Clean"


def test_assignment_rule(browser, db):
    room = db.get(Room, 1)
    assert assignment_problem(db, room, 1) == "Not ready (Clean)"
    assert cleaning(browser("house"), "Inspected").json()["problem"] is None
    db.expire_all()
    assert assignment_problem(db, room, 1) is None
    assert assignment_problem(db, room, 2) == "Not the reserved room type"
    for change, back, text in [
        (dict(active=False), dict(active=True), "Inactive"),
        (dict(operational="OutOfOrder"), dict(operational="InService"), "Out of order"),
        (dict(cleaning="Dirty"), dict(cleaning="Inspected"), "Not ready (Dirty)"),
    ]:
        set_room(db, **change)
        assert assignment_problem(db, room, 1) == text
        set_room(db, **back)
    occupy(db)
    assert assignment_problem(db, room, 1) == "Occupied"


def test_checkout_marks_room_dirty(db):
    set_room(db, cleaning="Inspected")
    stay = occupy(db)
    room = db.get(Room, 1)
    db.info["staff"] = 2
    after_checkout(db, room)
    db.rollback()
    assert db.get(Room, 1).cleaning == "Inspected" and len(rows(db)) == 1

    stay.status, stay.checked_out_at = "CheckedOut", 10
    after_checkout(db, room)
    db.commit()
    last = rows(db)[-1]
    assert db.get(Room, 1).cleaning == "Dirty"
    assert (last.actor_type, last.staff_id) == ("SYSTEM", None)
    assert json.loads(last.after)["event"] == "AUTO_CHECKOUT"
    assert assignment_problem(db, room, 1) == "Not ready (Dirty)"


def test_shortage_warning_stays_until_resolved(browser, db):
    # The single Panorama Suite (room 6, type 3) is booked.
    booked = reserve(db, type_id=3)
    db.commit()
    c = browser("house")
    assert c.get("/api/housekeeping").json()["shortages"] == []
    r = operation(c, "OutOfOrder", 6, reason="Water leak").json()
    assert r["operational"] == "OutOfOrder"
    # A later sign-in still sees it.
    for reader in [c, browser("house")]:
        d = reader.get("/api/housekeeping").json()
        assert d["shortages"] == ["Panorama Suite"]
    operation(c, "InService", 6)
    assert c.get("/api/housekeeping").json()["shortages"] == []
    db.expire_all()
    assert db.get(Reservation, booked.id).status == "Confirmed"


def test_history_view(browser):
    c = browser("house")
    cleaning(c, "Inspected")
    history = c.get("/api/housekeeping/1/history").json()["history"]
    assert len(history) == 2
    assert history[0]["actor"] == "house"
    assert history[0]["before"]["cleaning"] == "Clean"
    assert history[1]["before"] is None and history[1]["actor"] == "SYSTEM"
    assert c.get("/api/housekeeping/99/history").status_code == 404
