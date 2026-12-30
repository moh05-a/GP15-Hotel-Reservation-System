"""PROVISIONAL shared tables, so v0.7.0 can run before v0.2.0-v0.6.0 are merged.

Anas owns rooms and Yousef owns guests and reservations. When their inventory module
reaches main, keep theirs and drop this file. Field names follow feature/04-guest-records.
Money is stored as integer fils. Times are UTC epoch seconds.
"""

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)

from .core import Base


class RoomType(Base):
    __tablename__ = "room_type"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    description = Column(String, nullable=False, default="")
    capacity = Column(Integer, nullable=False)
    rate = Column(Integer, nullable=False)
    __table_args__ = (CheckConstraint("capacity > 0"), CheckConstraint("rate >= 0"))


class Room(Base):
    __tablename__ = "room"
    id = Column(Integer, primary_key=True)
    number = Column(String, unique=True, nullable=False)
    room_type_id = Column(ForeignKey("room_type.id"), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    cleaning = Column(String, nullable=False, default="Dirty")
    operational = Column(String, nullable=False, default="InService")


class RoomHistory(Base):
    __tablename__ = "room_history"
    id = Column(Integer, primary_key=True)
    room_id = Column(ForeignKey("room.id"), nullable=False)
    at = Column(Integer, nullable=False)
    actor_type = Column(String, nullable=False)
    staff_id = Column(ForeignKey("staff_user.id"))
    reason = Column(String, nullable=False)
    before = Column(JSON, nullable=False)
    after = Column(JSON, nullable=False)


class Guest(Base):
    __tablename__ = "guest"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    phone = Column(String)
    email = Column(String)


class Reservation(Base):
    __tablename__ = "reservation"
    id = Column(Integer, primary_key=True)
    guest_id = Column(ForeignKey("guest.id"), nullable=False)
    room_type_id = Column(ForeignKey("room_type.id"), nullable=False)
    arrival = Column(Date, nullable=False)
    departure = Column(Date, nullable=False)
    guests = Column(Integer, nullable=False)
    status = Column(String, nullable=False)
    reference = Column(String, unique=True)
    nightly_rate = Column(Integer)
    version = Column(Integer, nullable=False, default=1)


class Stay(Base):
    __tablename__ = "stay"
    id = Column(Integer, primary_key=True)
    reservation_id = Column(ForeignKey("reservation.id"), unique=True, nullable=False)
    room_id = Column(ForeignKey("room.id"), nullable=False)
    verified_by = Column(ForeignKey("staff_user.id"), nullable=False)
    identity_verified = Column(Boolean, nullable=False)
    checked_in_at = Column(Integer, nullable=False)
    checked_out_at = Column(Integer)
    status = Column(String, nullable=False)
    __table_args__ = (
        CheckConstraint("identity_verified = 1"),
        # The database itself refuses a second active stay in one room.
        Index(
            "one_active_stay_per_room",
            "room_id",
            unique=True,
            sqlite_where=text("status = 'CheckedIn'"),
        ),
    )
