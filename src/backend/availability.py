from datetime import date

from fastapi import APIRouter, Query
from sqlalchemy import select

from .core import DB, require, today
from .inventory import RoomType, counts_at
from .rooms import money, type_view

router = APIRouter(prefix="/api")


def validate(db, arrival, departure, party):
    require(
        today(db) <= arrival < departure
        and (departure - arrival).days <= 365
        and 0 < party <= 100,
        "Check dates, party size and 365-night limit.",
        422,
    )


def check_space(db, type_id, arrival, departure, party, exclude=None):
    validate(db, arrival, departure, party)
    t = db.get(RoomType, type_id)
    require(t and t.capacity >= party, "Room type unavailable for this party.", 422)
    require(
        counts_at(db, [type_id], arrival, departure, exclude)[type_id] > 0,
        "Sold out on one or more nights.",
    )
    return t


@router.get("/types")
def types(db: DB):
    return [type_view(t) for t in db.scalars(select(RoomType).order_by(RoomType.id))]


@router.get("/availability")
def search(
    db: DB,
    arrival: date,
    departure: date,
    party: int = Query(gt=0, le=100),
    type_id: int | None = Query(None, gt=0),
):
    validate(db, arrival, departure, party)
    eligible = {
        t.id: t
        for t in db.scalars(
            select(RoomType).where(RoomType.capacity >= party).order_by(RoomType.rate)
        )
        if type_id is None or type_id == t.id
    }
    counts = counts_at(db, eligible, arrival, departure)
    return [
        {
            **type_view(t),
            "remaining": counts[k],
            "total": money(t.rate * (departure - arrival).days),
        }
        for k, t in eligible.items()
        if counts[k] > 0
    ]
