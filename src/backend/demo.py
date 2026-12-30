"""Demo database: python -m src.backend.demo

Adds synthetic bookings around today's date to the normal demo records.
Skipped when the database already holds a reservation.
"""

import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import DESK, StaffUser, hasher
from .billing import open_folio
from .core import now, today
from .inventory import Guest, Reservation, Room, RoomType, Stay, arrival_at
from .main import app, initialize
from .payments import record
from .rooms import history, snapshot


def add_bookings(db):
    if db.scalar(select(Reservation.id)):
        return False
    king = db.scalar(select(RoomType).where(RoomType.name == "Courtyard King"))
    suite = db.scalar(select(RoomType).where(RoomType.name == "Panorama Suite"))
    for number in ("104", "105"):
        db.add(room := Room(number=number, type_id=king.id))
        db.flush()
        history(db, room, None)
    rooms = {room.number: room for room in db.scalars(select(Room))}
    for number in ("101", "102", "104", "105", "301"):
        before = snapshot(rooms[number])
        rooms[number].cleaning = "Inspected"
        if number == "104":
            rooms[number].operational = "OutOfOrder"
        history(db, rooms[number], before)

    code = hasher.hash(secrets.token_urlsafe(18))  # nobody knows these demo codes
    bookings = {}
    for name, reference, kind, start, nights, status in [
        ("Lina Example", "DEMO-TODAY", king, 0, 2, "Confirmed"),
        ("Omar Example", "DEMO-YESTERDAY", king, -1, 2, "Confirmed"),
        ("Rana Example", "DEMO-SUITE", suite, 0, 1, "Confirmed"),
        ("Sami Example", "DEMO-NOSHOW", king, -3, 1, "NoShow"),
        ("Huda Example", "DEMO-DEPARTING", king, -2, 2, "CheckedIn"),
    ]:
        guest = Guest(name=name, phone="0790000000", email="guest@example.com")
        db.add(guest)
        db.flush()
        arrival = today(db) + timedelta(days=start)
        created = now(db) - 7 * 86400
        bookings[reference] = r = Reservation(
            guest_id=guest.id,
            contact=guest.email,
            type_id=kind.id,
            arrival=arrival,
            departure=arrival + timedelta(days=nights),
            party=1,
            status=status,
            owner="demo",
            request_id=reference,
            fingerprint=reference,
            created_at=created,
            expires_at=created + 300,
            reference=reference,
            code_hash=code,
            quote=kind.rate,
            rate=kind.rate,
            total=kind.rate * nights,
        )
        db.add(r)
    db.flush()
    for r in bookings.values():
        key = f"demo:{r.reference}"
        record(db, r.id, "Booking", r.total, "Successful", key, key)
    r = bookings["DEMO-DEPARTING"]
    s = Stay(
        reservation_id=r.id,
        room_id=rooms["105"].id,
        staff_id=db.scalar(select(StaffUser.id).where(StaffUser.role == DESK)),
        identity_verified=True,
        checked_in_at=arrival_at(r.arrival) + 3600,
        status="CheckedIn",
    )
    db.add(s)
    db.flush()
    open_folio(db, s, r)
    return True


if __name__ == "__main__":
    initialize(app, True)
    with Session(app.state.engine, info={"clock": app.state.clock}) as session:
        added = add_bookings(session)
        session.commit()
    print("Demo bookings added." if added else "Bookings already exist. Nothing added.")
