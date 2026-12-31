"""Manager dashboard (FR-OP-04). Read-only.

Period metrics use [start_date, end_date). Occupancy and revenue stop at tonight,
because later nights have not happened. Room readiness, overdue departures and room
shortages always show the current state.
"""

import json
from collections import Counter
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter
from sqlalchemy import select

from .auth import MANAGER, staff
from .billing import earned_lines
from .core import DB, ZONE, now, require, today
from .housekeeping import shortages
from .inventory import (
    Reservation,
    Room,
    RoomStatusHistory,
    Stay,
    no_show_at,
    occupied_until,
    overdue,
)
from .rooms import money

router = APIRouter(prefix="/api/dashboard")

DAY = timedelta(days=1)
MAX_NIGHTS = 366


def read_date(value):
    try:
        day = date.fromisoformat(value)
    except ValueError:
        day = None
    # fromisoformat also reads forms such as 20300601.
    require(day and day.isoformat() == value, "Use dates in the form YYYY-MM-DD.", 400)
    return day


def period(db, start, end):
    start = today(db) if start is None else read_date(start)
    if end is None:
        require(start < date.max, "Choose an earlier start date.", 400)
        end = start + DAY
    else:
        end = read_date(end)
    require(end > start, "End date must be after the start date.", 400)
    require(
        (end - start).days <= MAX_NIGHTS, f"Choose at most {MAX_NIGHTS} nights.", 400
    )
    return start, end


def nights(start, end):
    return {start + DAY * i for i in range((end - start).days)}


def local_day(at):
    return datetime.fromtimestamp(at, ZONE).date()


def midnight_after(day):
    return int(datetime.combine(day + DAY, time(), ZONE).timestamp())


def occupied_nights(db, start, end):
    """Set of (room, night) from the recorded check-in date up to the check-out date.

    A guest who arrives late did not occupy the booked night before check-in.
    """
    found = set()
    for stay, booking in db.execute(
        select(Stay, Reservation)
        .join(Reservation, Reservation.id == Stay.reservation_id)
        .where(Reservation.arrival < end)
    ):
        if stay.checked_out_at is None:
            # The availability rule: an overdue guest keeps the room for tonight.
            left = occupied_until(db, booking)
        else:
            left = local_day(stay.checked_out_at)
        first, last = max(start, local_day(stay.checked_in_at)), min(end, left)
        if first < last:
            found |= {(stay.room_id, night) for night in nights(first, last)}
    return found


def usable_nights(db, start, end):
    """Set of (room, night) for rooms active and InService at the end of each day."""
    records = {}
    for row in db.scalars(select(RoomStatusHistory).order_by(RoomStatusHistory.id)):
        records.setdefault(row.room_id, []).append((row.at, json.loads(row.after)))
    found = set()
    for room, changes in records.items():
        for night in nights(start, end):
            limit = midnight_after(night)
            state = next((s for at, s in reversed(changes) if at < limit), None)
            if state and state["active"] and state["operational"] == "InService":
                found.add((room, night))
    return found


def arrivals(db, start, end):
    """Confirmed bookings still expected. A lapsed one is a no-show, even before cleanup."""
    return sum(
        now(db) < no_show_at(day)
        for day in db.scalars(
            select(Reservation.arrival).where(
                Reservation.status == "Confirmed",
                Reservation.arrival >= start,
                Reservation.arrival < end,
            )
        )
    )


def departures(db, start, end):
    return len(
        db.scalars(
            select(Stay.id)
            .join(Reservation, Reservation.id == Stay.reservation_id)
            .where(
                Stay.status == "CheckedIn",
                Reservation.departure >= start,
                Reservation.departure < end,
            )
        ).all()
    )


def overdue_departures(db):
    """Guests still checked in after 12:00 on their departure date, on any earlier day."""
    active = select(Reservation).where(Reservation.status == "CheckedIn")
    return sum(overdue(db, booking) for booking in db.scalars(active))


def revenue(db, start, end):
    """Earned revenue in fils before tax, from folio lines by service date.

    Payments, refunds and tax are not folio lines, so they are never counted.
    """
    return sum(
        -amount if kind == "Credit" else amount
        for kind, amount in earned_lines(db, start, end)
    )


def readiness(db):
    """Each active room is counted once, using the first matching condition."""
    counts = dict(inspected=0, clean=0, dirty=0, occupied=0, out_of_order=0)
    in_use = set(db.scalars(select(Stay.room_id).where(Stay.status == "CheckedIn")))
    for room in db.scalars(select(Room).where(Room.active)):
        if room.operational == "OutOfOrder":
            counts["out_of_order"] += 1
        elif room.id in in_use:
            counts["occupied"] += 1
        else:
            counts[room.cleaning.lower()] += 1
    return counts


@router.get("/metrics")
def metrics(db: DB, start_date: str | None = None, end_date: str | None = None):
    # The role is checked first, so a refused request reads no hotel data.
    staff(db, MANAGER)
    start, end = period(db, start_date, end_date)
    counted = min(end, today(db) + DAY)
    occupied, usable, earned = set(), set(), None
    if counted > start:
        occupied = occupied_nights(db, start, counted)
        # An occupied night was available, so the rate cannot pass 100%.
        usable = usable_nights(db, start, counted) | occupied
        earned = revenue(db, start, counted)
    # Bound the detail view while keeping the entire selected period in the KPIs.
    used = Counter(day for _, day in occupied)
    available = Counter(day for _, day in usable)
    trend = []
    for day in sorted(nights(max(start, counted - 14 * DAY), counted)):
        trend.append(
            dict(
                day=day,
                occupancy=round(100 * used[day] / available[day], 1)
                if available[day]
                else None,
                revenue=money(revenue(db, day, day + DAY)),
            )
        )
    return dict(
        trend=trend,
        start_date=start,
        end_date=end,
        occupancy_rate=(
            round(100 * len(occupied) / len(usable), 1) if usable else None
        ),
        occupied_room_nights=len(occupied),
        eligible_room_nights=len(usable),
        expected_arrivals=arrivals(db, start, end),
        expected_departures=departures(db, start, end),
        overdue_departures=overdue_departures(db),
        recognized_revenue=None if earned is None else money(earned),
        room_readiness=readiness(db),
        room_shortages=shortages(db),
    )
