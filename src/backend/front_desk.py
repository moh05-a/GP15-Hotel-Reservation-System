"""Arrival and departure (FR-CI-01 to FR-CI-04). Rules: docs/front_desk_rules.md."""

import json
import os
from datetime import timedelta

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import Field, StrictBool
from sqlalchemy import select

from .auth import DESK, StaffUser, staff
from .billing import (
    amount,
    bill_of,
    close_folio,
    folio_of,
    lines,
    open_folio,
    subtotal,
    totals,
)
from .core import DB, Input, audit, now, require, today
from .inventory import (
    Guest,
    Reservation,
    Room,
    RoomStatusHistory,
    RoomType,
    Stay,
    arrival_at,
    checkout_at,
    no_show_at,
    overdue,
)
from .rooms import snapshot

router = APIRouter(prefix="/api/front-desk")
READY = {"Inspected"}  # design_v0.9.0_housekeeping.md: Clean is not enough

def setting(name, default, high):
    text = os.getenv(name, default)
    if not text.isdecimal() or int(text) > high:
        raise ValueError(f"{name} must be a whole number from 0 to {high}.")
    return int(text)


LATE_GRACE = setting("HOTEL_LATE_GRACE_MINUTES", "120", 720) * 60
LATE_PERCENT = setting("HOTEL_LATE_FEE_PERCENT", "50", 100)


def active_stay(db, room):
    return db.scalar(
        select(Stay.id).where(Stay.room_id == room.id, Stay.status == "CheckedIn")
    )


def room_problem(db, room, type_id):
    """The shared assignment rule: why a room cannot be assigned, or None if it can."""
    if room.type_id != type_id:
        return "Not the reserved room type"
    if not room.active:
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
    if now(db) < arrival_at(r.arrival):
        return "Check-in opens at 14:00 on the arrival date."
    if now(db) >= no_show_at(r.arrival):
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
                r.rate,
                r.departure + timedelta(days=n),
            )
        )
    after_grace = now(db) > checkout_at(day) + LATE_GRACE
    if after_grace and LATE_PERCENT:
        # Whole fils, rounded half up.
        fee = (r.rate * LATE_PERCENT + 50) // 100
        extra.append(("Extra", f"Late checkout ({LATE_PERCENT}% of a night)", fee, day))
    if extra:
        return "Late", "Late departure. The charges below will be added.", extra
    if after_grace:
        return "Late", "Late departure. No late fee is set.", extra
    if now(db) > checkout_at(day):
        return "On time", "Late departure within the free period.", extra
    return "On time", "Standard departure.", extra


def booking_view(db, r):
    return dict(
        id=r.id,
        version=r.version,
        reference=r.reference,
        status=r.status,
        guest=db.get(Guest, r.guest_id).name,
        guests=r.party,
        room_type=db.get(RoomType, r.type_id).name,
        arrival=r.arrival,
        departure=r.departure,
    )


def stay_view(db, s):
    r = db.get(Reservation, s.reservation_id)
    folio = folio_of(db, s)
    require(folio, "This stay has no folio. Ask the manager to check it.")
    view = dict(
        id=s.id,
        status=s.status,
        room=db.get(Room, s.room_id).number,
        verified_by=db.get(StaffUser, s.staff_id).username,
        checked_in_at=s.checked_in_at,
        checked_out_at=s.checked_out_at,
        booking=booking_view(db, r),
        folio=dict(
            status=folio.status,
            lines=[
                dict(
                    kind=x.kind,
                    description=x.description,
                    date=x.service_date,
                    amount=amount(x),
                )
                for x in lines(db, folio)
            ],
        )
        | bill_of(db, r, folio),
        checkout=None,
    )
    if s.status == "CheckedIn":
        timing, note, extra = departure_terms(db, r)
        total = view["folio"]["subtotal"] + sum(x[2] for x in extra)
        view["checkout"] = dict(
            timing=timing,
            note=note,
            charges=[dict(description=x[1], date=x[3], amount=x[2]) for x in extra],
            total=total,
            balance=totals(db, r, total)["balance"],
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
    stays = db.execute(
        select(Stay, Reservation)
        .join(Reservation, Reservation.id == Stay.reservation_id)
        .where(Stay.status == "CheckedIn")
        .order_by(Stay.id)
    )
    return dict(
        arrivals=[
            booking_view(db, r) for r in due if now(db) < no_show_at(r.arrival)
        ],
        stays=[
            dict(
                id=s.id,
                room=db.get(Room, s.room_id).number,
                booking=booking_view(db, r),
                overdue=overdue(db, r),
            )
            for s, r in stays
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
        select(Room).where(Room.type_id == r.type_id).order_by(Room.number)
    )
    return booking_view(db, r) | dict(
        problem=arrival_problem(db, r),
        rooms=[
            dict(id=x.id, number=x.number, problem=room_problem(db, x, r.type_id))
            for x in rooms
        ],
    )


class CheckIn(Input):
    # The version of the booking on the screen when the ID was compared.
    version: int = Field(gt=0, strict=True)
    verified: StrictBool
    room_id: int | None = Field(None, gt=0, strict=True)  # not needed for a refusal


@router.post("/reservations/{key}/check-in")
def check_in(key: int, b: CheckIn, db: DB):
    user = staff(db, DESK)
    r = db.get(Reservation, key)
    require(r, "Unknown booking.", 404)
    require(b.version == r.version, "This booking changed. Check the ID again.")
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
    problem = room_problem(db, room, r.type_id)
    require(not problem, f"Room {room.number} cannot be assigned: {problem}.")
    s = Stay(
        reservation_id=r.id,
        room_id=room.id,
        staff_id=user.id,
        identity_verified=True,
        checked_in_at=now(db),
        status="CheckedIn",
    )
    r.status = "CheckedIn"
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
    before = snapshot(room)
    room.cleaning = "Dirty"
    after = json.loads(snapshot(room)) | {"event": "AUTO_CHECKOUT"}
    db.add(
        RoomStatusHistory(
            room_id=room.id,
            at=now(db),
            actor_type="SYSTEM",
            before=before,
            after=json.dumps(after),
        )
    )


class CheckOut(Input):
    # The total the receptionist saw. A later charge must be shown before it is accepted.
    expected_total: int = Field(ge=0, strict=True)
    # Also changes with tax, payments and refunds. Negative when the guest is owed money.
    expected_balance: int = Field(strict=True)
    early_confirmed: StrictBool = False


@router.post("/stays/{key}/check-out")
def check_out(key: int, b: CheckOut, db: DB):
    staff(db, DESK)
    s = db.get(Stay, key)
    require(s, "Unknown stay.", 404)
    require(s.status == "CheckedIn", "This stay is already checked out.")
    r = db.get(Reservation, s.reservation_id)
    folio = folio_of(db, s)
    require(
        folio and folio.status == "Open" and r.status == "CheckedIn",
        "The stay, booking and folio do not match. Ask the manager to check them.",
    )
    timing, _, extra = departure_terms(db, r)
    require(
        timing != "Early" or b.early_confirmed,
        "Confirm the early departure with the guest first.",
    )
    due = subtotal(db, folio) + sum(x[2] for x in extra)
    require(
        b.expected_total == due
        and b.expected_balance == totals(db, r, due)["balance"],
        "The charges or payments have changed. Review them and try again.",
    )
    close_folio(db, s, extra)
    s.status, s.checked_out_at = "CheckedOut", now(db)
    r.status = "CheckedOut"
    release_room(db, db.get(Room, s.room_id))
    audit(db, "stay.check_out", "Stay", s.id, detail=timing)
    db.flush()
    return stay_view(db, s)

