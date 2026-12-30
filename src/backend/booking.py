import secrets
from datetime import date
from typing import Literal

from fastapi import APIRouter
from pydantic import Field, StrictBool
from sqlalchemy import select

from .auth import DESK, hasher, session, staff
from .availability import check_space
from .core import DB, WRITE_LIMIT, Input, audit, digest, now, require, throttle
from .guests import Profile, new_guest
from .inventory import Guest, Reservation, RoomType
from .payments import check_clear, prior, reverse, simulate
from .rooms import money

router = APIRouter(prefix="/api/holds")
Mode = Literal["approve", "decline", "uncertain"]


def request_key():
    return Field(pattern=r"^[a-zA-Z0-9_-]{8,80}$")


class Hold(Input):
    type_id: int = Field(gt=0, strict=True)
    arrival: date
    departure: date
    party: int = Field(gt=0, le=100, strict=True)
    profile: Profile
    guest_id: int | None = Field(default=None, gt=0, strict=True)
    verified: StrictBool = False
    request_id: str = request_key()


class Payment(Input):
    attempt_id: str = request_key()
    mode: Mode


def deadlines(db):
    for r in db.scalars(
        select(Reservation).where(
            Reservation.status == "Pending", Reservation.expires_at <= now(db)
        )
    ):
        r.status = "Expired"
        audit(db, "hold.expire", "Reservation", r.id, system=True)


def owner(db):
    if session(db):
        user = staff(db, DESK)
        return digest(db.info["owner"] + ":" + str(user.id))
    return db.info["owner"]


def current(db, origin):
    return db.scalar(
        select(Reservation).where(
            Reservation.owner == origin,
            Reservation.status == "Pending",
            Reservation.expires_at > now(db),
        )
    )


def hold_view(db, r):
    t = db.get(RoomType, r.type_id)
    return dict(
        id=r.id,
        status=r.status,
        arrival=r.arrival,
        departure=r.departure,
        party=r.party,
        room=t.name,
        rate=money(r.quote),
        total=money(r.quote * (r.departure - r.arrival).days),
        expires_at=r.expires_at,
        now=now(db),
    )


@router.get("/current")
def resume(db: DB):
    r = current(db, owner(db))
    return hold_view(db, r) if r else None


@router.post("")
def hold(b: Hold, db: DB):
    origin = owner(db)
    throttle(db, "hold", WRITE_LIMIT)
    fp = digest(b.model_dump_json(exclude={"request_id"}))
    previous = db.scalar(
        select(Reservation).where(
            Reservation.owner == origin, Reservation.request_id == b.request_id
        )
    )
    if previous:
        require(
            previous.fingerprint == fp
            and previous.status == "Pending"
            and previous.expires_at > now(db),
            "This request has already been used.",
        )
        return hold_view(db, previous)
    active = current(db, origin)
    if active:
        require(active.fingerprint == fp, "Finish or release your current hold first.")
        return hold_view(db, active)
    t = check_space(db, b.type_id, b.arrival, b.departure, b.party)
    if b.guest_id:
        staff(db, DESK)
        guest = db.get(Guest, b.guest_id)
        require(guest and b.verified, "Verify the returning guest.", 422)
    else:
        guest = new_guest(db, b.profile)
    created = now(db)
    r = Reservation(
        guest_id=guest.id,
        contact=b.profile.email,
        type_id=b.type_id,
        arrival=b.arrival,
        departure=b.departure,
        party=b.party,
        quote=t.rate,
        owner=origin,
        request_id=b.request_id,
        fingerprint=fp,
        created_at=created,
        expires_at=created + 300,
        status="Pending",
    )
    db.add(r)
    db.flush()
    audit(db, "hold.create", "Reservation", r.id)
    return hold_view(db, r)


def owned(db, key):
    r = db.get(Reservation, key)
    require(r and r.owner == owner(db), "Hold not found.", 404)
    return r


@router.post("/{key}/release")
def release(key: int, db: DB):
    r = owned(db, key)
    require(r.status == "Pending", "This hold is no longer available.")
    r.status = "Cancelled"
    audit(db, "hold.release", "Reservation", r.id)
    return {"status": r.status}


def issue_code(r):
    code = secrets.token_urlsafe(18)
    r.code_hash = hasher.hash(code)
    return code


@router.post("/{key}/pay")
def pay(key: int, b: Payment, db: DB):
    r = owned(db, key)
    throttle(db, "pay", WRITE_LIMIT)
    attempt = f"book:{r.id}:{b.attempt_id}"
    fp = digest(b.model_dump_json())
    old = prior(db, attempt, fp)
    if old:
        result = (
            "Reversed" if old.status == "Successful" and not r.reference else old.status
        )
        return {"status": r.status, "payment": result, "replayed": True}
    require(r.status == "Pending" and now(db) < r.expires_at, "This hold is closed.")
    check_clear(db, r)
    amount = r.quote * (r.departure - r.arrival).days
    p = simulate(db, r, "Booking", amount, b.mode, attempt, fp)
    if p.status != "Successful":
        return hold_view(db, r) | {"payment": p.status}
    code = issue_code(r)
    if now(db) >= r.expires_at:
        r.code_hash = None
        r.status = "Expired"
        reverse(db, p)
        audit(db, "hold.late", "Reservation", key)
        return {"status": "Expired", "payment": "Reversed"}
    r.reference = "DA-" + secrets.token_hex(6).upper()
    r.status = "Confirmed"
    r.total = amount
    r.rate = r.quote
    audit(db, "booking.confirm", "Reservation", key)
    db.flush()
    return dict(status=r.status, reference=r.reference, code=code, total=money(r.total))
