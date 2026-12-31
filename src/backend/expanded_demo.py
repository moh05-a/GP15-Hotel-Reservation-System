"""Create a new synthetic hotel. Run with python -m src.backend.expanded_demo."""

import os
import secrets
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import billing, housekeeping, payments
from .auth import DESK, HOUSE, StaffUser, hasher
from .core import ROOT, today, unix
from .inventory import (
    Guest,
    Reservation,
    Room,
    RoomType,
    Stay,
    arrival_at,
    checkout_at,
    ensure_safe,
)
from .main import initialize, make_app
from .rooms import history, snapshot

DAY = timedelta(days=1)
FLOORS = {
    "Courtyard King": 12,
    "Terrace Twin": 10,
    "Panorama Suite": 6,
    "Standard Single": 6,
    "Deluxe King": 8,
    "Family Room": 8,
}
NAMES = """Lina Nasser,Omar Samir,Rana Khalil,Sami Salem,Huda Adil,Dana Saleh,Yara Omar,
Tariq Habib,Layla Saad,Maya Haddad,Basil Fares,Noor Mansour,Kareem Musa,Adam Faris,
Rami Aziz,Hala Said,Nabil Jamal,Sara Ali,Malik Jad,Jana Salim,Aya Hassan,Samir Rami,
Dima Karam,Salma Amal,Leen Anwar,Yousef Saleh,Fadi Mahmoud,Nadia Amin,Amir Eid,Tala Sami"""


def populate(db, day):
    desk = db.scalar(select(StaffUser.id).where(StaffUser.role == DESK))
    house = db.scalar(select(StaffUser.id).where(StaffUser.role == HOUSE))

    def at(timestamp, actor=desk):
        db.info.update(clock=lambda: timestamp, staff=actor)

    for name, capacity, rate, description in [
        (
            "Standard Single",
            1,
            30000,
            "A bright hideaway for one with a writing desk and a window seat.",
        ),
        (
            "Deluxe King",
            2,
            65000,
            "A spacious king room with a walnut headboard and a quiet reading corner.",
        ),
        (
            "Family Room",
            4,
            75000,
            "A double bed and two singles give everyone space to settle in.",
        ),
    ]:
        db.add(
            RoomType(name=name, capacity=capacity, rate=rate, description=description)
        )
    db.flush()
    kinds = {t.name: t for t in db.scalars(select(RoomType))}
    rooms = {r.number: r for r in db.scalars(select(Room))}

    def condition(room, state):
        before = snapshot(room)
        room.cleaning = state
        housekeeping.record(db, room, before, "CLEANING_UPDATED")

    at(arrival_at(day - 35 * DAY), house)
    for floor, (name, count) in enumerate(FLOORS.items(), 1):
        for i in range(1, count + 1):
            number = str(100 * floor + i)
            if number not in rooms:
                rooms[number] = room = Room(number=number, type_id=kinds[name].id)
                db.add(room)
                db.flush()
                history(db, room, None)
            condition(rooms[number], "Inspected")

    guests = [
        Guest(
            name=name.strip(), email=f"guest{i:02}@example.com", phone=f"070000{i:04}"
        )
        for i, name in enumerate(NAMES.split(","), 1)
    ]
    db.add_all(guests)
    db.flush()

    def reserve(index, ref, number, offset, nights, status):
        room = rooms[str(number)]
        kind = db.get(RoomType, room.type_id)
        guest = guests[index]
        start = day + offset * DAY
        created = arrival_at(start - 16 * DAY)
        at(created + 60)
        r = Reservation(
            guest_id=guest.id,
            contact=guest.email,
            type_id=kind.id,
            arrival=start,
            departure=start + nights * DAY,
            party=1 + index % kind.capacity,
            owner="synthetic",
            request_id=ref,
            fingerprint=ref,
            created_at=created,
            expires_at=created + 300,
            reference=ref,
            status=status,
            code_hash=hasher.hash(secrets.token_urlsafe(18)),
            quote=kind.rate,
            rate=kind.rate,
            total=kind.rate * nights,
        )
        db.add(r)
        db.flush()
        paid = payments.record(db, r.id, "Booking", r.total, "Successful", ref, ref)
        if status == "Cancelled":
            at(created + 86400)
            payments.record(
                db, r.id, "Refund", r.total, "Refunded", ref + "-refund", ref, paid.id
            )
        if status not in ("CheckedIn", "CheckedOut"):
            return
        assert not housekeeping.assignment_problem(db, room, kind.id)
        checkin = arrival_at(start) + 1800
        at(checkin)
        stay = Stay(
            reservation_id=r.id,
            room_id=room.id,
            staff_id=desk,
            identity_verified=True,
            checked_in_at=checkin,
            status="CheckedIn",
        )
        db.add(stay)
        db.flush()
        folio = billing.open_folio(db, stay, r)
        if index % 3 == 0:
            billing.post(db, folio, "Extra", "Breakfast", 5500, start, ref + "-meal")
        if status == "CheckedOut":
            end = checkout_at(r.departure) - 1800
            at(end)
            billing.close_folio(db, stay, [])
            due = folio.total - r.total
            if due:
                payments.record(
                    db, r.id, "Additional", due, "Successful", ref + "-settle", ref
                )
            billing.create_invoice(db, folio, r, ref + "-invoice")
            stay.status, stay.checked_out_at = status, end
            housekeeping.after_checkout(db, room)
            at(end + 3600, house)
            condition(room, "Clean")
            at(end + 5400, house)
            condition(room, "Inspected")
            db.flush()

    for i, number in enumerate(sorted(rooms)[:18]):
        reserve(i, f"PAST-{i + 1:02}", number, -13 + i % 8, 1 + i % 3, "CheckedOut")
    for i, number in enumerate(
        [105, 106, 107, 108, 201, 202, 203, 301, 401, 501, 502, 601, 602]
    ):
        reserve(
            4 + i,
            "DEMO-DEPARTING" if not i else f"STAY-{i:02}",
            number,
            -3 + i % 3,
            3 if i < 3 else 5,
            "CheckedIn",
        )
    for i, number in enumerate([101, 301, 201, 501, 601, 401]):
        reserve(
            [0, 1, 2, 3, 17, 18][i],
            [
                "DEMO-TODAY",
                "DEMO-SUITE",
                "DEMO-TWIN",
                "DEMO-DELUXE",
                "DEMO-FAMILY",
                "DEMO-SINGLE",
            ][i],
            number,
            0,
            2,
            "Confirmed",
        )
    for i in range(12):
        reserve(
            (19 + i) % 30,
            f"NEXT-{i + 1:02}",
            101 + (i % 6) * 100,
            5 + i // 2,
            2 + i % 3,
            "Confirmed",
        )
    for i in range(3):
        reserve(20 + i, f"CANCEL-{i + 1:02}", 101, 2 + i, 1, "Cancelled")
        reserve(23 + i, f"NO-SHOW-{i + 1:02}", 501, -7 + i, 1, "NoShow")

    blocked_at = checkout_at(day - DAY)
    for number in ["109", "110", "206", "207", "404", "506", "604", "605"]:
        at(blocked_at, house)
        room = rooms[number]
        # Returning a repaired room to service starts a new cleaning cycle.
        before = snapshot(room)
        room.operational = "OutOfOrder"
        housekeeping.record(db, room, before, "ROOM_BLOCKED", reason="Window repairs")
        if number in ("110", "605"):
            continue
        at(blocked_at + 3 * 3600, house)
        before = snapshot(room)
        room.operational, room.cleaning = "InService", "Dirty"
        housekeeping.record(db, room, before, "BLOCK_CLEARED")
        if number in ("206", "404", "604"):
            at(blocked_at + 4 * 3600, house)
            condition(room, "Clean")
    db.flush()
    at(checkout_at(day))
    for kind in kinds.values():
        ensure_safe(db, kind.id)


def create(path, clock=unix):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)
    app = make_app(path, clock)
    try:
        with Session(app.state.engine, info={"clock": clock}) as db:
            day = today(db)
            app.state.clock = lambda: arrival_at(day - 40 * DAY)
            initialize(app, True)
            populate(db, day)
            db.commit()
    finally:
        app.state.engine.dispose()


if __name__ == "__main__":
    target = Path(os.getenv("HOTEL_DB", ROOT / "data/dara-expanded.sqlite3"))
    try:
        create(target)
    except FileExistsError:
        raise SystemExit(f"{target} already exists. Choose a new HOTEL_DB path.")
    print(f"Created {target} with 50 rooms, 30 guests and 55 reservations.")
