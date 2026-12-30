"""Shared reservation and stay data for inventory safety. No check-in workflow here."""

from datetime import datetime, time, timedelta

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    and_,
    or_,
    select,
)

from .core import ZONE, Base, now, require, today


class RoomType(Base):
    __tablename__ = "room_type"
    id = Column(Integer, primary_key=True)
    name = Column(String(collation="NOCASE"), nullable=False, unique=True)
    description = Column(String, nullable=False)
    capacity = Column(Integer, nullable=False)
    rate = Column(Integer, nullable=False)
    __table_args__ = (CheckConstraint("capacity>0 AND rate>=0"),)


class Room(Base):
    __tablename__ = "room"
    id = Column(Integer, primary_key=True)
    number = Column(String(collation="NOCASE"), unique=True, nullable=False)
    type_id = Column(ForeignKey("room_type.id"), nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    cleaning = Column(String, nullable=False, default="Clean")
    operational = Column(String, nullable=False, default="InService")
    __table_args__ = (
        CheckConstraint(
            "cleaning IN ('Dirty','Clean','Inspected') AND operational IN ('InService','OutOfOrder')"
        ),
    )


class RoomStatusHistory(Base):
    __tablename__ = "room_status_history"
    id = Column(Integer, primary_key=True)
    room_id = Column(ForeignKey("room.id"), nullable=False)
    staff_id = Column(ForeignKey("staff_user.id"))
    actor_type = Column(String, nullable=False)
    at = Column(Integer, nullable=False)
    before = Column(String)
    after = Column(String, nullable=False)


class Guest(Base):
    __tablename__ = "guest"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    phone = Column(String, nullable=False)


class Reservation(Base):
    __tablename__ = "reservation"
    id = Column(Integer, primary_key=True)
    guest_id = Column(ForeignKey("guest.id"), nullable=False)
    type_id = Column(ForeignKey("room_type.id"), nullable=False, index=True)
    arrival = Column(Date, nullable=False)
    departure = Column(Date, nullable=False)
    party = Column(Integer, nullable=False)
    contact = Column(String, nullable=False)
    status = Column(String, nullable=False, index=True)
    owner = Column(String, nullable=False, index=True)
    request_id = Column(String, nullable=False)
    fingerprint = Column(String, nullable=False)
    created_at = Column(Integer, nullable=False)
    expires_at = Column(Integer, nullable=False)
    reference = Column(String, unique=True)
    code_hash = Column(String)
    quote = Column(Integer, nullable=False)
    rate = Column(Integer)
    total = Column(Integer)
    version = Column(Integer, nullable=False, default=1)
    __table_args__ = (
        UniqueConstraint("owner", "request_id"),
        CheckConstraint(
            "arrival < departure AND party>0 AND quote>=0 AND expires_at=created_at+300"
        ),
        CheckConstraint(
            "status IN ('Pending','Expired','Cancelled','Confirmed','CheckedIn','CheckedOut','NoShow')"
        ),
        CheckConstraint(
            "(status IN ('Pending','Expired','Cancelled') AND reference IS NULL AND rate IS NULL AND total IS NULL AND code_hash IS NULL) OR (status IN ('Confirmed','CheckedIn','CheckedOut','NoShow','Cancelled') AND reference IS NOT NULL AND code_hash IS NOT NULL AND rate>=0 AND total>=0 AND rate IS NOT NULL AND total IS NOT NULL)"
        ),
    )
    __mapper_args__ = {"version_id_col": version}


class Stay(Base):
    __tablename__ = "stay"
    id = Column(Integer, primary_key=True)
    reservation_id = Column(ForeignKey("reservation.id"), nullable=False, unique=True)
    room_id = Column(ForeignKey("room.id"), nullable=False)
    staff_id = Column(ForeignKey("staff_user.id"), nullable=False)
    identity_verified = Column(Boolean, nullable=False)
    checked_in_at = Column(Integer, nullable=False)
    checked_out_at = Column(Integer)
    status = Column(String, nullable=False)
    __table_args__ = (
        Index(
            "one_active_room", room_id, unique=True, sqlite_where=status == "CheckedIn"
        ),
        CheckConstraint(
            "identity_verified=1 AND ((status='CheckedIn' AND checked_out_at IS NULL) OR (status='CheckedOut' AND checked_out_at IS NOT NULL))"
        ),
    )


def arrival_at(day):
    return int(datetime.combine(day, time(14), ZONE).timestamp())


def no_show_at(day):
    return int(datetime.combine(day + timedelta(days=1), time(12), ZONE).timestamp())


def checkout_at(day):
    return int(datetime.combine(day, time(12), ZONE).timestamp())


def overdue(db, r):
    """The guest is still checked in after 12:00 on the departure date."""
    return r.status == "CheckedIn" and now(db) >= checkout_at(r.departure)


def occupied_until(db, r):
    """An overdue guest keeps the room tonight, checked again each day until checkout."""
    if overdue(db, r):
        return max(r.departure, today(db) + timedelta(days=1))
    return r.departure


def commitments(db):
    return select(Reservation).where(
        or_(
            Reservation.status == "CheckedIn",
            Reservation.status == "Confirmed",
            and_(Reservation.status == "Pending", Reservation.expires_at > now(db)),
        )
    )


def counts_at(db, types, start, end, exclude=None):
    """Each room contributes a unit. Each live reservation consumes one, never a second for Stay."""
    free = {k: 0 for k in types}
    for k in db.scalars(
        select(Room.type_id).where(
            Room.type_id.in_(list(types)), Room.active, Room.operational == "InService"
        )
    ):
        free[k] += 1
    # Sweep date boundaries, applying simultaneous arrivals and departures together.
    events = {k: {} for k in types}
    q = commitments(db).where(
        Reservation.type_id.in_(list(types)),
        Reservation.arrival < end,
        # An overdue stay can still hold a room after its booked departure.
        or_(Reservation.departure > start, Reservation.status == "CheckedIn"),
    )
    if exclude is not None:
        q = q.where(Reservation.id != exclude)
    for r in db.scalars(q):
        if r.status == "Confirmed" and now(db) >= no_show_at(r.arrival):
            continue
        a, b = max(start, r.arrival), min(end, occupied_until(db, r))
        if a >= b:
            continue
        changes = events[r.type_id]
        changes[a] = changes.get(a, 0) - 1
        changes[b] = changes.get(b, 0) + 1
    for k, changes in events.items():
        current = free[k]
        for day in sorted(changes):
            current += changes[day]
            free[k] = min(free[k], current)
    return free


def ensure_safe(db, type_id):
    end = max(
        (
            occupied_until(db, r)
            for r in db.scalars(commitments(db).where(Reservation.type_id == type_id))
        ),
        default=today(db),
    )
    if end > today(db):
        require(
            counts_at(db, [type_id], today(db), end)[type_id] >= 0,
            "This change would displace a reservation.",
        )
