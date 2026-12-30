"""Arrival and departure (FR-CI-01 to FR-CI-04). Rules: docs/front_desk_rules.md."""

import os
from datetime import datetime, time, timedelta

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import Field, StrictBool
from sqlalchemy import select

from .auth import DESK, StaffUser, staff
from .billing import close_folio, folio_of, lines, open_folio, subtotal
from .core import DB, ZONE, Input, audit, now, require, today
from .inventory import Guest, Reservation, Room, RoomHistory, RoomType, Stay

router = APIRouter(prefix="/api/front-desk")
READY = {"Inspected"}  # design_v0.9.0_housekeeping.md: Clean is not enough
LATE_GRACE = int(os.getenv("HOTEL_LATE_GRACE_MINUTES", "120")) * 60
LATE_PERCENT = int(os.getenv("HOTEL_LATE_FEE_PERCENT", "50"))


def at(day, hour):
    return int(datetime.combine(day, time(hour), ZONE).timestamp())


def active_stay(db, room):
    return db.scalar(
        select(Stay.id).where(Stay.room_id == room.id, Stay.status == "CheckedIn")
    )


def room_problem(db, room, room_type_id):
    """The shared assignment rule: why a room cannot be assigned, or None if it can."""
    if room.room_type_id != room_type_id:
        return "Not the reserved room type"
    if not room.is_active:
        return "Inactive"
    if room.operational != "InService":
        return "Out of order"
    if active_stay(db, room):
        return "Occupied"
    if room.cleaning not in READY:
        return f"Not ready ({room.cleaning})"
    return None


def arrival_problem(db, r):
    if r.status != "Confirmed":
        return f"This booking is {r.status} and cannot be checked in."
    if now(db) < at(r.arrival, 14):
        return "Check-in opens at 14:00 on the arrival date."
    if now(db) >= at(r.arrival + timedelta(days=1), 12):
        return "The arrival deadline has passed. This booking is a no-show."
    return None


def departure_terms(db, r):
    """Provisional early/late policy. Returns (timing, note, extra folio lines)."""
    day, extra = today(db), []
    if day < r.departure:
        return "Early", "Early departure. All booked nights stay charged.", extra
    for n in range((day - r.departure).days):
        extra.append(
            (
                "Accommodation",
                "Extra night",
                r.nightly_rate,
                r.departure + timedelta(days=n),
            )
        )
    if now(db) > at(day, 12) + LATE_GRACE and LATE_PERCENT:
        # Whole fils, rounded half up.
        fee = (r.nightly_rate * LATE_PERCENT + 50) // 100
        extra.append(("Extra", f"Late checkout ({LATE_PERCENT}% of a night)", fee, day))
    if extra:
        return "Late", "Late departure. The charges below will be added.", extra
    if now(db) > at(day, 12):
        return "On time", "Late departure within the free period.", extra
    return "On time", "Standard departure.", extra


def booking_view(db, r):
    return dict(
        id=r.id,
        reference=r.reference,
        status=r.status,
        guest=db.get(Guest, r.guest_id).name,
        guests=r.guests,
        room_type=db.get(RoomType, r.room_type_id).name,
        arrival=r.arrival,
        departure=r.departure,
    )


def stay_view(db, s):
    r = db.get(Reservation, s.reservation_id)
    folio = folio_of(db, s)
    view = dict(
        id=s.id,
        status=s.status,
        room=db.get(Room, s.room_id).number,
        verified_by=db.get(StaffUser, s.verified_by).username,
        checked_in_at=s.checked_in_at,
        checked_out_at=s.checked_out_at,
        booking=booking_view(db, r),
        folio=dict(
            status=folio.status,
            subtotal=subtotal(db, folio),
            lines=[
                dict(
                    kind=x.kind,
                    description=x.description,
                    date=x.service_date,
                    amount=x.quantity * x.unit_price,
                )
                for x in lines(db, folio)
            ],
        ),
        checkout=None,
    )
    if s.status == "CheckedIn":
        timing, note, extra = departure_terms(db, r)
        view["checkout"] = dict(
            timing=timing,
            note=note,
            charges=[dict(description=x[1], date=x[3], amount=x[2]) for x in extra],
            total=view["folio"]["subtotal"] + sum(x[2] for x in extra),
        )
    return view


@router.get("/today")
def overview(db: DB):
    staff(db, DESK)
    due = db.scalars(
        select(Reservation)
        .where(
            Reservation.status == "Confirmed",
            Reservation.arrival.in_([today(db), today(db) - timedelta(days=1)]),
        )
        .order_by(Reservation.arrival, Reservation.id)
    )
    stays = db.scalars(select(Stay).where(Stay.status == "CheckedIn").order_by(Stay.id))
    return dict(
        arrivals=[
            booking_view(db, r) for r in due if now(db) < at(r.arrival + timedelta(1), 12)
        ],
        stays=[
            dict(
                id=s.id,
                room=db.get(Room, s.room_id).number,
                booking=booking_view(db, db.get(Reservation, s.reservation_id)),
            )
            for s in stays
        ],
    )


@router.get("/arrivals/{reference}")
def find_arrival(reference: str, db: DB):
    staff(db, DESK)
    r = db.scalar(
        select(Reservation).where(Reservation.reference == reference.strip().upper())
    )
    require(r, "Unknown booking reference.", 404)
    rooms = db.scalars(
        select(Room).where(Room.room_type_id == r.room_type_id).order_by(Room.number)
    )
    return booking_view(db, r) | dict(
        problem=arrival_problem(db, r),
        rooms=[
            dict(id=x.id, number=x.number, problem=room_problem(db, x, r.room_type_id))
            for x in rooms
        ],
    )


class CheckIn(Input):
    verified: StrictBool
    room_id: int | None = Field(None, gt=0, strict=True)  # not needed for a refusal


@router.post("/reservations/{key}/check-in")
def check_in(key: int, b: CheckIn, db: DB):
    user = staff(db, DESK)
    r = db.get(Reservation, key)
    require(r, "Unknown booking.", 404)
    if not b.verified:
        # Returned rather than raised, so the audit record is committed.
        audit(db, "stay.identity_rejected", "Reservation", r.id, outcome="REJECTED")
        return JSONResponse(
            {"detail": "The ID does not match this booking. Check-in refused."}, 409
        )
    require(b.room_id, "Choose a room.", 422)
    problem = arrival_problem(db, r)
    require(not problem, problem)
    room = db.get(Room, b.room_id)
    require(room, "Unknown room.", 404)
    problem = room_problem(db, room, r.room_type_id)
    require(not problem, f"Room {room.number} cannot be assigned: {problem}.")
    s = Stay(
        reservation_id=r.id,
        room_id=room.id,
        verified_by=user.id,
        identity_verified=True,
        checked_in_at=now(db),
        status="CheckedIn",
    )
    r.status = "CheckedIn"
    r.version += 1
    db.add(s)
    db.flush()
    open_folio(db, s, r)
    audit(db, "stay.check_in", "Stay", s.id, detail=f"room {room.number}")
    db.flush()
    return stay_view(db, s)


@router.get("/stays/{key}")
def view_stay(key: int, db: DB):
    staff(db, DESK)
    s = db.get(Stay, key)
    require(s, "Unknown stay.", 404)
    return stay_view(db, s)


def release_room(db, room):
    """Checkout leaves the room Dirty. v0.9.0 can replace this with its own service."""
    before = dict(cleaning=room.cleaning, operational=room.operational)
    room.cleaning = "Dirty"
    db.add(
        RoomHistory(
            room_id=room.id,
            at=now(db),
            actor_type="SYSTEM",
            reason="AUTO_CHECKOUT",
            before=before,
            after=before | {"cleaning": "Dirty"},
        )
    )


class CheckOut(Input):
    # The total the receptionist saw. A later charge must be shown before it is accepted.
    expected_total: int = Field(ge=0, strict=True)
    early_confirmed: StrictBool = False


@router.post("/stays/{key}/check-out")
def check_out(key: int, b: CheckOut, db: DB):
    staff(db, DESK)
    s = db.get(Stay, key)
    require(s, "Unknown stay.", 404)
    require(s.status == "CheckedIn", "This stay is already checked out.")
    r = db.get(Reservation, s.reservation_id)
    timing, _, extra = departure_terms(db, r)
    require(
        timing != "Early" or b.early_confirmed,
        "Confirm the early departure with the guest first.",
    )
    due = subtotal(db, folio_of(db, s)) + sum(x[2] for x in extra)
    require(
        b.expected_total == due, "The charges have changed. Review them and try again."
    )
    close_folio(db, s, extra)
    s.status, s.checked_out_at = "CheckedOut", now(db)
    r.status = "CheckedOut"
    r.version += 1
    release_room(db, db.get(Room, s.room_id))
    audit(db, "stay.check_out", "Stay", s.id, detail=timing)
    db.flush()
    return stay_view(db, s)


def seed(db):
    """Synthetic records for the demo. Skipped when real room data already exists."""
    if db.scalar(select(RoomType.id)):
        return
    day = today(db)
    standard = RoomType(name="Standard", capacity=2, rate=40000)
    suite = RoomType(name="Suite", capacity=4, rate=90000)
    db.add_all([standard, suite])
    db.flush()
    rooms = {}
    for number, kind, cleaning, operational in [
        ("101", standard, "Inspected", "InService"),
        ("102", standard, "Inspected", "InService"),
        ("103", standard, "Clean", "InService"),
        ("104", standard, "Inspected", "OutOfOrder"),
        ("105", standard, "Inspected", "InService"),
        ("201", suite, "Inspected", "InService"),
    ]:
        rooms[number] = Room(
            number=number, room_type_id=kind.id, cleaning=cleaning, operational=operational
        )
        db.add(rooms[number])
    bookings = {}
    for name, reference, kind, start, nights, status in [
        ("Lina Example", "DEMO-TODAY", standard, 0, 2, "Confirmed"),
        ("Omar Example", "DEMO-YESTERDAY", standard, -1, 2, "Confirmed"),
        ("Rana Example", "DEMO-SUITE", suite, 0, 1, "Confirmed"),
        ("Sami Example", "DEMO-NOSHOW", standard, -3, 1, "NoShow"),
        ("Huda Example", "DEMO-DEPARTING", standard, -2, 2, "CheckedIn"),
    ]:
        guest = Guest(name=name, phone="0790000000", email="guest@example.com")
        db.add(guest)
        db.flush()
        bookings[reference] = r = Reservation(
            guest_id=guest.id,
            room_type_id=kind.id,
            arrival=day + timedelta(days=start),
            departure=day + timedelta(days=start + nights),
            guests=1,
            status=status,
            reference=reference,
            nightly_rate=kind.rate,
        )
        db.add(r)
    db.flush()
    r = bookings["DEMO-DEPARTING"]
    s = Stay(
        reservation_id=r.id,
        room_id=rooms["105"].id,
        verified_by=db.scalar(select(StaffUser.id).where(StaffUser.role == DESK)),
        identity_verified=True,
        checked_in_at=at(r.arrival, 15),
        status="CheckedIn",
    )
    db.add(s)
    db.flush()
    open_folio(db, s, r)
