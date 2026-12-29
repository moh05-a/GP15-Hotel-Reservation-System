"""Room conditions and readiness (FR-OP-01 to FR-OP-03).

Cleaning and operational status are independent. Occupancy comes from an active stay.
Check-in should call require_assignable. Check-out should call after_checkout.
"""

import json
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field
from sqlalchemy import select

from .auth import HOUSE, MANAGER, StaffUser, staff
from .core import DB, Input, audit, now, require, today
from .inventory import Room, RoomStatusHistory, RoomType, Stay, ensure_safe
from .rooms import room_view, snapshot

router = APIRouter(prefix="/api/housekeeping")

# Manual cleaning changes. Every other pair is rejected.
CLEANING = {("Dirty", "Clean"), ("Clean", "Inspected"), ("Clean", "Dirty")}
# Proposed in the design. Add "Clean" here if the team decides that Clean is enough.
READY = {"Inspected"}


class CleaningInput(Input):
    cleaning: Literal["Dirty", "Clean", "Inspected"]


class OperationInput(Input):
    operational: Literal["InService", "OutOfOrder"]
    reason: str | None = Field(default=None, max_length=240)
    expected_end: date | None = None


def is_occupied(db, room):
    return bool(
        db.scalar(
            select(Stay.id).where(Stay.room_id == room.id, Stay.status == "CheckedIn")
        )
    )


def assignment_problem(db, room, type_id=None):
    """Return why the room cannot be assigned, or None when it is ready."""
    if type_id is not None and room.type_id != type_id:
        return "Room is not the reserved type."
    if not room.active:
        return "Room is inactive."
    if room.operational != "InService":
        return "Room is out of order."
    if is_occupied(db, room):
        return "Room is occupied."
    if room.cleaning not in READY:
        return "Room is not ready. It must be " + " or ".join(sorted(READY)) + "."
    return None


def require_assignable(db, room, type_id):
    """Call inside the check-in transaction, before the stay is added."""
    problem = assignment_problem(db, room, type_id)
    require(problem is None, problem)


def record(db, room, before, event, *, system=False, **detail):
    """Add one history row. Its after value also holds the event and any block details."""
    after = json.loads(snapshot(room)) | {"event": event}
    after |= {k: v for k, v in detail.items() if v is not None}
    db.add(
        RoomStatusHistory(
            room_id=room.id,
            staff_id=None if system else db.info["staff"],
            actor_type="SYSTEM" if system else "STAFF",
            at=now(db),
            before=before,
            after=json.dumps(after),
        )
    )


def after_checkout(db, room):
    """Set the room to Dirty as SYSTEM. The caller commits it with the departure."""
    before = snapshot(room)
    room.cleaning = "Dirty"
    record(db, room, before, "AUTO_CHECKOUT", system=True)


def block_details(db, room):
    """Reason and expected end of the current block."""
    if room.operational != "OutOfOrder":
        return {}
    for row in db.scalars(
        select(RoomStatusHistory.after)
        .where(RoomStatusHistory.room_id == room.id)
        .order_by(RoomStatusHistory.id.desc())
    ):
        data = json.loads(row)
        if data.get("event") == "ROOM_BLOCKED":
            return data
    return {}


def view(db, room):
    block = block_details(db, room)
    return room_view(db, room) | dict(
        type=db.get(RoomType, room.type_id).name,
        reason=block.get("reason"),
        expected_end=block.get("expected_end"),
        problem=assignment_problem(db, room),
    )


def overcommitted(db, type_id):
    """True when current reservations need more rooms of this type than are usable."""
    try:
        ensure_safe(db, type_id)
    except HTTPException:
        return True
    return False


def editable(db, key):
    staff(db, HOUSE)
    room = db.get(Room, key)
    require(room, "Room not found.", 404)
    require(room.active, "Room is inactive.", 400)
    require(not is_occupied(db, room), "Room is occupied.", 400)
    return room


@router.get("")
def board(db: DB):
    staff(db, HOUSE)
    return dict(
        rooms=[view(db, r) for r in db.scalars(select(Room).order_by(Room.number))]
    )


@router.put("/{key}/cleaning")
def change_cleaning(key: int, b: CleaningInput, db: DB):
    room = editable(db, key)
    require(room.operational == "InService", "Room is out of order.", 400)
    require(
        (room.cleaning, b.cleaning) in CLEANING,
        f"A room cannot go from {room.cleaning} to {b.cleaning}.",
        400,
    )
    before = snapshot(room)
    room.cleaning = b.cleaning
    record(db, room, before, "CLEANING_UPDATED")
    audit(db, "room.cleaning", "Room", room.id, detail=b.cleaning)
    db.flush()
    return view(db, room)


@router.put("/{key}/operation")
def change_operation(key: int, b: OperationInput, db: DB):
    room = editable(db, key)
    require(
        room.operational != b.operational, f"Room is already {b.operational}.", 400
    )
    blocking = b.operational == "OutOfOrder"
    if blocking:
        require(b.reason, "Give a reason for blocking the room.", 400)
        require(
            b.expected_end is None or b.expected_end >= today(db),
            "Expected end date is in the past.",
            400,
        )
    before = snapshot(room)
    room.operational = b.operational
    if blocking:
        record(
            db,
            room,
            before,
            "ROOM_BLOCKED",
            reason=b.reason,
            expected_end=b.expected_end.isoformat() if b.expected_end else None,
        )
    else:
        # Repaired rooms go through the full cleaning cycle again.
        room.cleaning = "Dirty"
        record(db, room, before, "BLOCK_CLEARED")
    audit(db, "room.operation", "Room", room.id, detail=b.operational)
    db.flush()
    # A broken room is always blocked. Reservations are never cancelled here.
    return view(db, room) | dict(
        overcommitted=blocking and overcommitted(db, room.type_id)
    )


@router.get("/{key}/history")
def room_history(key: int, db: DB):
    user = staff(db)
    require(user.role in (HOUSE, MANAGER), "Your staff role cannot do that.", 403)
    require(db.get(Room, key), "Room not found.", 404)
    rows = db.execute(
        select(RoomStatusHistory, StaffUser.username)
        .outerjoin(StaffUser, StaffUser.id == RoomStatusHistory.staff_id)
        .where(RoomStatusHistory.room_id == key)
        .order_by(RoomStatusHistory.id.desc())
    )
    return dict(
        history=[
            dict(
                id=h.id,
                at=h.at,
                actor=name or h.actor_type,
                before=json.loads(h.before) if h.before else None,
                after=json.loads(h.after),
            )
            for h, name in rows
        ]
    )
