import json
from decimal import Decimal

from fastapi import APIRouter
from pydantic import Field, StrictBool
from sqlalchemy import select

from .auth import MANAGER, staff
from .core import DB, Input, audit, now, require
from .inventory import (
    Reservation,
    Room,
    RoomStatusHistory,
    RoomType,
    Stay,
    commitments,
    ensure_safe,
)

router = APIRouter(prefix="/api")


def money(fils):
    return f"{Decimal(fils) / 1000:.3f}"


class TypeInput(Input):
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=480)
    capacity: int = Field(gt=0, le=100, strict=True)
    rate: str = Field(pattern=r"^[0-9]{1,6}(\.[0-9]{1,3})?$")


class RoomInput(Input):
    number: str = Field(pattern=r"^[A-Za-z0-9-]{1,12}$")
    type_id: int = Field(gt=0, strict=True)
    active: StrictBool = True


def type_view(t):
    return dict(
        id=t.id,
        name=t.name,
        description=t.description,
        capacity=t.capacity,
        rate=money(t.rate),
    )


def room_view(db, r):
    occupied = db.scalar(
        select(Stay.id).where(Stay.room_id == r.id, Stay.status == "CheckedIn")
    )
    return dict(
        id=r.id,
        number=r.number,
        type_id=r.type_id,
        cleaning=r.cleaning,
        operational=r.operational,
        active=r.active,
        occupied=bool(occupied),
    )


@router.get("/rooms")
def rooms(db: DB):
    staff(db)
    return dict(
        types=[
            type_view(t) for t in db.scalars(select(RoomType).order_by(RoomType.id))
        ],
        rooms=[
            room_view(db, r) for r in db.scalars(select(Room).order_by(Room.number))
        ],
    )


def save_type(db, b, key=None):
    staff(db, MANAGER)
    t = RoomType() if key is None else db.get(RoomType, key)
    require(t, "Room type not found.", 404)
    require(
        db.scalar(
            select(RoomType.id).where(RoomType.name == b.name, RoomType.id != key)
        )
        is None,
        "Type name already exists.",
    )
    if key:
        require(
            not db.scalar(
                commitments(db).where(
                    Reservation.type_id == key, Reservation.party > b.capacity
                )
            ),
            "Capacity is below a booked party size.",
        )
    t.name, t.description, t.capacity, t.rate = (
        b.name,
        b.description,
        b.capacity,
        int(Decimal(b.rate) * 1000),
    )
    db.add(t)
    db.flush()
    audit(db, "type.update" if key else "type.create", "RoomType", t.id)
    return type_view(t)


@router.post("/types")
def create_type(b: TypeInput, db: DB):
    return save_type(db, b)


@router.put("/types/{key}")
def edit_type(key: int, b: TypeInput, db: DB):
    return save_type(db, b, key)


def snapshot(r):
    return json.dumps(
        dict(
            number=r.number,
            type_id=r.type_id,
            active=r.active,
            cleaning=r.cleaning,
            operational=r.operational,
        )
    )


def history(db, r, old):
    actor = db.info.get("staff")
    db.add(
        RoomStatusHistory(
            room_id=r.id,
            staff_id=actor,
            actor_type="STAFF" if actor else "SYSTEM",
            at=now(db),
            before=old,
            after=snapshot(r),
        )
    )


def save_room(db, b, key=None):
    staff(db, MANAGER)
    r = Room() if key is None else db.get(Room, key)
    require(r and db.get(RoomType, b.type_id), "Unknown room or type.", 404)
    require(
        not db.scalar(select(Room.id).where(Room.number == b.number, Room.id != key)),
        "Room number already exists.",
    )
    old = snapshot(r) if key else None
    prior = r.type_id
    if key and (prior != b.type_id or not b.active or r.number != b.number):
        require(not room_view(db, r)["occupied"], "Room is occupied.")
    r.number, r.type_id, r.active = b.number.upper(), b.type_id, b.active
    db.add(r)
    db.flush()
    if prior:
        ensure_safe(db, prior)
    history(db, r, old)
    audit(db, "room.update" if key else "room.create", "Room", r.id)
    return room_view(db, r)


@router.post("/rooms")
def create_room(b: RoomInput, db: DB):
    return save_room(db, b)


@router.put("/rooms/{key}")
def edit_room(key: int, b: RoomInput, db: DB):
    return save_room(db, b, key)


def seed(db):
    if db.scalar(select(RoomType.id)):
        return
    for i, (name, desc, cap, rate, qty) in enumerate(
        [
            (
                "Courtyard King",
                "A quiet king bed, reading nook and windows onto the sandstone courtyard.",
                2,
                40000,
                3,
            ),
            (
                "Terrace Twin",
                "Two beds and a shaded terrace overlooking the hills of Amman.",
                2,
                52500,
                2,
            ),
            (
                "Panorama Suite",
                "Separate lounge, a king bed and two singles with city views.",
                4,
                89000,
                1,
            ),
        ],
        1,
    ):
        t = RoomType(name=name, description=desc, capacity=cap, rate=rate)
        db.add(t)
        db.flush()
        for j in range(1, qty + 1):
            r = Room(number=str(i * 100 + j), type_id=t.id)
            db.add(r)
            db.flush()
            history(db, r, None)
