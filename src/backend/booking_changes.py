from datetime import date

from fastapi import APIRouter
from pydantic import Field, StrictBool
from sqlalchemy import select

from .auth import DESK, dummy, staff, verify
from .availability import check_space
from .booking import Mode, issue_code, request_key
from .core import (
    DB,
    WRITE_LIMIT,
    AuditEvent,
    Input,
    audit,
    digest,
    now,
    require,
    throttle,
    today,
)
from .inventory import Reservation, RoomType, arrival_at, no_show_at
from .payments import (
    PaymentTransaction,
    check_clear,
    prior,
    queue_refund,
    reverse,
    simulate,
)
from .rooms import money

router = APIRouter(prefix="/api/bookings")


class Access(Input):
    reference: str = Field(min_length=1, max_length=40)
    code: str | None = Field(default=None, max_length=100)


class Reset(Input):
    reference: str = Field(min_length=1, max_length=40)
    verified: StrictBool


class Command(Access):
    request_id: str = request_key()
    version: int = Field(strict=True, gt=0)


class Change(Command):
    arrival: date
    departure: date
    party: int = Field(gt=0, le=100, strict=True)
    contact: str = Field(max_length=150, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    mode: Mode | None = None


def deadlines(db):
    for r in db.scalars(
        select(Reservation).where(
            Reservation.status == "Confirmed", Reservation.arrival < today(db)
        )
    ):
        if now(db) >= no_show_at(r.arrival):
            r.status = "NoShow"
            audit(db, "booking.no_show", "Reservation", r.id, system=True)


def authorize(db, b):
    if b.code is None:
        staff(db, DESK)
    else:
        throttle(db, "code", failures=True)
    r = db.scalar(
        select(Reservation).where(Reservation.reference == b.reference.upper())
    )
    if b.code is not None:
        ok = verify(r.code_hash if r else dummy, b.code)
        require(ok and r, "Booking credentials do not match.", 403)
        db.info.pop("guess", None)
    require(r, "Unknown reservation.", 404)
    return r


def view(db, r):
    return dict(
        reference=r.reference,
        room=db.get(RoomType, r.type_id).name,
        arrival=r.arrival,
        departure=r.departure,
        party=r.party,
        contact=r.contact,
        status=r.status,
        total=money(r.total),
        refund_pending=bool(
            db.scalar(
                select(PaymentTransaction.id).where(
                    PaymentTransaction.reservation_id == r.id,
                    PaymentTransaction.kind == "Refund",
                    PaymentTransaction.status.in_(["Pending", "NeedsReconciliation"]),
                )
            )
        ),
        rate=money(r.rate),
        version=r.version,
        can_cancel=r.status == "Confirmed" and now(db) < arrival_at(r.arrival),
        can_move=r.status == "Confirmed" and now(db) <= arrival_at(r.arrival) - 86400,
    )


@router.post("/view")
def lookup(b: Access, db: DB):
    r = authorize(db, b)
    audit(db, "booking.view", "Reservation", r.id)
    return view(db, r)


@router.post("/reset")
def reset(b: Reset, db: DB):
    staff(db, DESK)
    require(b.verified, "Verify the guest in person first.", 422)
    r = authorize(db, Access(reference=b.reference))
    require(
        r.status == "Confirmed", "Only confirmed bookings support code replacement."
    )
    code = issue_code(r)
    audit(db, "code.replace", "Reservation", r.id)
    return {"reference": r.reference, "code": code}


def command(db, b, action):
    r = authorize(db, b)
    fp = digest(b.model_dump_json(exclude={"code"}))
    actor = str(db.info.get("staff", "guest"))
    fingerprint = digest(actor + fp)
    old = db.scalar(
        select(AuditEvent).where(
            AuditEvent.target_type == "Reservation",
            AuditEvent.target_id == str(r.id),
            AuditEvent.action == action,
            AuditEvent.request_id == b.request_id,
        )
    )
    if old:
        require(
            old.detail == fingerprint, "Request key was reused with different details."
        )
        return r, fingerprint, True
    require(
        r.status == "Confirmed" and now(db) < arrival_at(r.arrival),
        "This booking can no longer be changed.",
    )
    require(r.version == b.version, "Booking changed. Look it up again.")
    return r, fingerprint, False


@router.post("/change")
def change(b: Change, db: DB):
    r, fp, replay = command(db, b, "booking.change")
    if replay:
        return view(db, r) | {"replayed": True}
    moved = (b.arrival, b.departure) != (r.arrival, r.departure)
    if moved:
        require(
            now(db) <= arrival_at(r.arrival) - 86400
            and now(db) < arrival_at(b.arrival),
            "Date changes require 24 hours’ notice and a future arrival.",
        )
    check_space(db, r.type_id, b.arrival, b.departure, b.party, r.id)
    total = (b.departure - b.arrival).days * r.rate
    delta = total - r.total
    attempt = f"change:{r.id}:{b.request_id}"
    if delta:
        check_clear(db, r)
    if delta > 0:
        require(b.mode, "Choose a simulated payment outcome for the increase.", 422)
        throttle(db, "pay", WRITE_LIMIT)
        require(
            not prior(db, attempt, fp), "This attempt already ran. Use a new attempt."
        )
        p = simulate(db, r, "Additional", delta, b.mode, attempt, fp)
        if p.status != "Successful":
            return view(db, r) | {"payment": p.status}
        if now(db) > arrival_at(r.arrival) - 86400 or now(db) >= arrival_at(b.arrival):
            reverse(db, p)
            return view(db, r) | {"payment": "Reversed"}
    if delta < 0:
        queue_refund(db, r, -delta, b.request_id)
    r.arrival, r.departure, r.party, r.total, r.contact = (
        b.arrival,
        b.departure,
        b.party,
        total,
        b.contact,
    )
    audit(db, "booking.change", "Reservation", r.id, key=b.request_id, detail=fp)
    db.flush()
    return view(db, r) | {"difference": money(delta)}


@router.post("/cancel")
def cancel(b: Command, db: DB):
    r, fp, replay = command(db, b, "booking.cancel")
    if replay:
        return view(db, r) | {"replayed": True}
    amount = r.total if now(db) <= arrival_at(r.arrival) - 86400 else 0
    if amount:
        check_clear(db, r)
        queue_refund(db, r, amount, "cancel:" + b.request_id)
    r.status = "Cancelled"
    audit(db, "booking.cancel", "Reservation", r.id, key=b.request_id, detail=fp)
    db.flush()
    return view(db, r) | {"refund": money(amount)}
