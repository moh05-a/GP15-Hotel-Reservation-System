"""Folios, invoices and simulated payments (FR-BL-01 to FR-BL-05). Rules: docs/billing_rules.md.

Payment records and refund settlement come from payments.py (v0.5.0). Money is integer fils.
"""

import os
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    select,
)

from .auth import DESK, staff
from .core import (
    DB,
    WRITE_LIMIT,
    Base,
    Input,
    audit,
    digest,
    now,
    require,
    throttle,
    today,
)
from .inventory import Guest, Reservation, Room, Stay
from .payments import (
    PaymentTransaction,
    check_clear,
    prior,
    queue_refund,
    reverse,
    simulate,
)

router = APIRouter(prefix="/api/billing")
TAX = Decimal(os.getenv("HOTEL_TAX_PERCENT", "16"))  # provisional, not agreed yet
if not 0 <= TAX <= 100:
    raise ValueError("HOTEL_TAX_PERCENT must be between 0 and 100.")


class Folio(Base):
    __tablename__ = "folio"
    id = Column(Integer, primary_key=True)
    stay_id = Column(ForeignKey("stay.id"), unique=True, nullable=False)
    status = Column(String, nullable=False, default="Open")
    opened_at = Column(Integer, nullable=False)
    closed_at = Column(Integer)
    # Saved at checkout, so a later tax setting cannot change a closed bill.
    tax_percent = Column(String)
    tax = Column(Integer)
    total = Column(Integer)
    __table_args__ = (
        CheckConstraint(
            "status = 'Open' OR (closed_at IS NOT NULL AND tax_percent IS NOT NULL"
            " AND tax IS NOT NULL AND total IS NOT NULL)"
        ),
    )


class FolioCharge(Base):
    __tablename__ = "folio_charge"
    id = Column(Integer, primary_key=True)
    folio_id = Column(ForeignKey("folio.id"), nullable=False)
    request_id = Column(String, unique=True, nullable=False)
    kind = Column(String, nullable=False)
    description = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Integer, nullable=False)
    service_date = Column(Date, nullable=False)
    posted_at = Column(Integer, nullable=False)
    __table_args__ = (
        CheckConstraint("kind IN ('Accommodation','Extra','Credit')"),
        CheckConstraint("quantity > 0"),
        CheckConstraint("unit_price >= 0"),
    )


class Invoice(Base):
    """A snapshot. No code path updates a row after it is issued."""

    __tablename__ = "invoice"
    id = Column(Integer, primary_key=True)
    folio_id = Column(ForeignKey("folio.id"), nullable=False)
    number = Column(String, unique=True, nullable=False)
    request_id = Column(String, nullable=False)
    issued_at = Column(Integer, nullable=False)
    snapshot = Column(JSON, nullable=False)
    tax_percent = Column(String, nullable=False)
    subtotal = Column(Integer, nullable=False)
    tax = Column(Integer, nullable=False)
    total = Column(Integer, nullable=False)
    __table_args__ = (
        UniqueConstraint("folio_id", "request_id"),
        CheckConstraint("subtotal >= 0 AND tax >= 0 AND total = subtotal + tax"),
    )


class RefundRequest(Base):
    """One row per accepted request, also when nothing was due."""

    __tablename__ = "refund_request"
    id = Column(Integer, primary_key=True)
    folio_id = Column(ForeignKey("folio.id"), nullable=False)
    request_id = Column(String, nullable=False)
    reason = Column(String, nullable=False)
    amount = Column(Integer, nullable=False)
    at = Column(Integer, nullable=False)
    __table_args__ = (
        UniqueConstraint("folio_id", "request_id"),
        CheckConstraint("amount >= 0"),
    )


# Folio. Increment 7 calls open_folio at check-in and close_folio at checkout.


def folio_of(db, stay):
    return db.scalar(select(Folio).where(Folio.stay_id == stay.id))


def lines(db, folio):
    return db.scalars(
        select(FolioCharge)
        .where(FolioCharge.folio_id == folio.id)
        .order_by(FolioCharge.service_date, FolioCharge.id)
    ).all()


def amount(line):
    value = line.quantity * line.unit_price
    return -value if line.kind == "Credit" else value


def subtotal(db, folio):
    return sum(amount(line) for line in lines(db, folio))


def post(db, folio, kind, description, price, day, key, quantity=1):
    require(folio.status == "Open", "This folio is closed.")
    line = FolioCharge(
        folio_id=folio.id,
        request_id=key,
        kind=kind,
        description=description,
        quantity=quantity,
        unit_price=price,
        service_date=day,
        posted_at=now(db),
    )
    db.add(line)
    return line


def open_folio(db, stay, reservation):
    """One accommodation line per booked night, at the booked rate."""
    require(reservation.rate is not None, "This booking has no saved rate.")
    folio = Folio(stay_id=stay.id, status="Open", opened_at=now(db))
    db.add(folio)
    db.flush()
    for n in range((reservation.departure - reservation.arrival).days):
        day = reservation.arrival + timedelta(days=n)
        post(
            db,
            folio,
            "Accommodation",
            "Room night",
            reservation.rate,
            day,
            f"night:{stay.id}:{day}",
        )
    audit(db, "folio.open", "Folio", folio.id)
    return folio


def close_folio(db, stay, adjustments):
    folio = folio_of(db, stay)
    require(folio and folio.status == "Open", "This stay has no open folio.")
    for n, item in enumerate(adjustments):
        post(db, folio, *item, f"checkout:{stay.id}:{n}")
    db.flush()
    charges = subtotal(db, folio)
    folio.tax_percent, folio.tax = str(TAX), tax_on(charges)
    folio.total = charges + folio.tax
    folio.status, folio.closed_at = "Closed", now(db)
    db.flush()
    audit(db, "folio.close", "Folio", folio.id)
    return folio


# Totals. Each payment is counted once and is never a folio line.


def tax_on(fils):
    """Tax once on the subtotal, rounded half up to a whole fils."""
    return int((Decimal(fils) * TAX / 100).quantize(Decimal(1), ROUND_HALF_UP))


def transactions(db, r):
    return db.scalars(
        select(PaymentTransaction)
        .where(PaymentTransaction.reservation_id == r.id)
        .order_by(PaymentTransaction.id)
    ).all()


def net_paid(db, r):
    """Settled debits minus completed refunds and reversals."""
    effect = {
        ("Booking", "Successful"): 1,
        ("Additional", "Successful"): 1,
        ("Refund", "Refunded"): -1,
        ("Reversal", "Reversed"): -1,
    }
    return sum(
        p.amount * effect.get((p.kind, p.status), 0) for p in transactions(db, r)
    )


def totals(db, r, charges):
    tax, paid = tax_on(charges), net_paid(db, r)
    return dict(
        subtotal=charges,
        tax_percent=str(TAX),
        tax=tax,
        total=charges + tax,
        paid=paid,
        balance=charges + tax - paid,
    )


def bill_of(db, r, folio):
    """An open bill uses the current tax setting. A closed bill keeps its saved figures."""
    if folio.status == "Open":
        return totals(db, r, subtotal(db, folio))
    paid = net_paid(db, r)
    return dict(
        subtotal=folio.total - folio.tax,
        tax_percent=folio.tax_percent,
        tax=folio.tax,
        total=folio.total,
        paid=paid,
        balance=folio.total - paid,
    )


def earned_lines(db, start, end):
    """For the v0.10.0 dashboard: (kind, positive fils) for service dates in [start, end)."""
    return [
        (line.kind, line.quantity * line.unit_price)
        for line in db.scalars(
            select(FolioCharge).where(
                FolioCharge.service_date >= start, FolioCharge.service_date < end
            )
        )
    ]


# API. Every action is for receptionists only and is checked on each request.


def line_view(line):
    return dict(
        kind=line.kind,
        description=line.description,
        date=line.service_date.isoformat(),
        quantity=line.quantity,
        unit_price=line.unit_price,
        amount=amount(line),
    )


def payment_view(p):
    return dict(
        id=p.id,
        kind=p.kind,
        amount=p.amount,
        status=p.status,
        at=p.at,
        original_id=p.original_id,
    )


def refund_views(db, r, folio):
    """Each refund request with the real state of its linked refund transactions."""
    found = []
    for x in db.scalars(
        select(RefundRequest)
        .where(RefundRequest.folio_id == folio.id)
        .order_by(RefundRequest.id)
    ):
        linked = f"refund:{r.id}:{refund_key(folio, x.request_id)}:"
        states = {
            p.status for p in transactions(db, r) if p.attempt_id.startswith(linked)
        }
        if not x.amount:
            status = "NotDue"
        elif states == {"Refunded"}:
            status = "Refunded"
        elif "NeedsReconciliation" in states:
            status = "NeedsReconciliation"
        else:
            status = "Pending"
        found.append(dict(request_id=x.request_id, amount=x.amount, status=status))
    return found


def refund_key(folio, request_id):
    return f"folio-{folio.id}-{request_id}"


def refund_answer(db, r, request):
    view = account_view(db, r)
    status = next(
        x["status"]
        for x in view["folio"]["refunds"]
        if x["request_id"] == request.request_id
    )
    return view | dict(refund=request.amount, refund_status=status)


def account_view(db, r):
    stay = db.scalar(select(Stay).where(Stay.reservation_id == r.id))
    folio = folio_of(db, stay) if stay else None
    payments = transactions(db, r)
    view = dict(
        reference=r.reference,
        status=r.status,
        guest=db.get(Guest, r.guest_id).name,
        arrival=r.arrival,
        departure=r.departure,
        room=db.get(Room, stay.room_id).number if stay else None,
        stay_id=stay.id if stay else None,
        payments=[payment_view(p) for p in payments],
        paid=net_paid(db, r),
        folio=None,
    )
    if folio:
        prefix = f"add:{folio.id}:"
        for row, payment in zip(view["payments"], payments):
            if payment.kind == "Additional" and payment.attempt_id.startswith(prefix):
                row["attempt_id"] = payment.attempt_id[len(prefix) :]
        view["folio"] = dict(
            id=folio.id,
            status=folio.status,
            # Only expose client operation IDs in the desk account, never in snapshots.
            lines=[
                line_view(x) | {"request_id": x.request_id.split(":")[-1]}
                if x.request_id.startswith(f"charge:{folio.id}:")
                else line_view(x)
                for x in lines(db, folio)
            ],
            refunds=refund_views(db, r, folio),
            invoices=[
                dict(
                    id=i.id,
                    number=i.number,
                    issued_at=i.issued_at,
                    total=i.total,
                    request_id=i.request_id,
                )
                for i in db.scalars(
                    select(Invoice)
                    .where(Invoice.folio_id == folio.id)
                    .order_by(Invoice.id)
                )
            ],
        ) | bill_of(db, r, folio)
    return view


def load(db, key):
    """Return the folio and its reservation after checking the role."""
    staff(db, DESK)
    folio = db.get(Folio, key)
    require(folio, "Unknown folio.", 404)
    return folio, db.get(Reservation, db.get(Stay, folio.stay_id).reservation_id)


@router.get("")
def overview(db: DB):
    staff(db, DESK)
    accounts = []
    for folio, stay, r in db.execute(
        select(Folio, Stay, Reservation)
        .join(Stay, Stay.id == Folio.stay_id)
        .join(Reservation, Reservation.id == Stay.reservation_id)
        .order_by(Folio.id.desc())
        .limit(40)
    ):
        accounts.append(
            dict(
                reference=r.reference,
                guest=db.get(Guest, r.guest_id).name,
                room=db.get(Room, stay.room_id).number,
                status=folio.status,
                balance=bill_of(db, r, folio)["balance"],
            )
        )
    review = [
        payment_view(p)
        | dict(reference=r.reference, guest=db.get(Guest, r.guest_id).name)
        for p, r in db.execute(
            select(PaymentTransaction, Reservation)
            .join(Reservation, Reservation.id == PaymentTransaction.reservation_id)
            .where(PaymentTransaction.status == "NeedsReconciliation")
            .order_by(PaymentTransaction.id)
        )
    ]
    return dict(accounts=accounts, review=review)


@router.get("/bookings/{reference}")
def find(reference: str, db: DB):
    staff(db, DESK)
    r = db.scalar(
        select(Reservation).where(Reservation.reference == reference.strip().upper())
    )
    require(r, "Unknown booking reference.", 404)
    return account_view(db, r)


REQUEST = r"^[a-zA-Z0-9_-]{8,80}$"
MONEY = r"^[0-9]{1,6}(\.[0-9]{1,3})?$"  # JOD, for example 12.500


def fils(text):
    return int(Decimal(text) * 1000)


class Charge(Input):
    kind: Literal["Extra", "Credit"] = "Extra"
    description: str = Field(min_length=2, max_length=120)
    quantity: int = Field(gt=0, le=1000, strict=True)
    unit_price: str = Field(pattern=MONEY)
    request_id: str = Field(pattern=REQUEST)


@router.post("/folios/{key}/charges")
def add_charge(key: int, b: Charge, db: DB):
    folio, r = load(db, key)
    request = f"charge:{folio.id}:{b.request_id}"
    price = fils(b.unit_price)
    old = db.scalar(select(FolioCharge).where(FolioCharge.request_id == request))
    if old:
        require(
            (old.kind, old.description, old.quantity, old.unit_price)
            == (b.kind, b.description, b.quantity, price),
            "This request was already used for another charge.",
        )
        return account_view(db, r)
    require(price > 0, "The price must be more than zero.", 422)
    if b.kind == "Credit":
        require(
            b.quantity * price <= subtotal(db, folio),
            "A credit cannot be more than the charges.",
        )
    line = post(db, folio, b.kind, b.description, price, today(db), request, b.quantity)
    db.flush()
    audit(db, "folio.charge", "FolioCharge", line.id, detail=b.kind)
    return account_view(db, r)


class Request(Input):
    request_id: str = Field(pattern=REQUEST)


def invoice_view(db, i):
    folio = db.get(Folio, i.folio_id)
    r = db.get(Reservation, db.get(Stay, folio.stay_id).reservation_id)
    return i.snapshot | dict(
        id=i.id,
        number=i.number,
        issued_at=i.issued_at,
        tax_percent=i.tax_percent,
        subtotal=i.subtotal,
        tax=i.tax,
        total=i.total,
        # The issued figures never change. This one follows later payments.
        balance_now=i.total - net_paid(db, r),
    )


@router.post("/folios/{key}/invoices")
def issue_invoice(key: int, b: Request, db: DB):
    folio, r = load(db, key)
    old = db.scalar(
        select(Invoice).where(
            Invoice.folio_id == folio.id, Invoice.request_id == b.request_id
        )
    )
    if old:
        return invoice_view(db, old)
    return create_invoice(db, folio, r, b.request_id)


def create_invoice(db, folio, r, request_id):
    stay = db.get(Stay, folio.stay_id)
    bill = bill_of(db, r, folio)
    # Writes are serialized, so the next number cannot be taken twice.
    number = (db.scalar(select(func.max(Invoice.id))) or 0) + 1
    i = Invoice(
        folio_id=folio.id,
        number=f"INV-{number:06}",
        request_id=request_id,
        issued_at=now(db),
        snapshot=dict(
            reference=r.reference,
            guest=db.get(Guest, r.guest_id).name,
            room=db.get(Room, stay.room_id).number,
            arrival=r.arrival.isoformat(),
            departure=r.departure.isoformat(),
            lines=[line_view(x) for x in lines(db, folio)],
            paid=bill["paid"],
            balance=bill["balance"],
        ),
        tax_percent=bill["tax_percent"],
        subtotal=bill["subtotal"],
        tax=bill["tax"],
        total=bill["total"],
    )
    db.add(i)
    db.flush()
    audit(db, "invoice.issue", "Invoice", i.id, detail=i.number)
    return invoice_view(db, i)


@router.get("/invoices/{key}")
def view_invoice(key: int, db: DB):
    staff(db, DESK)
    i = db.get(Invoice, key)
    require(i, "Unknown invoice.", 404)
    return invoice_view(db, i)


class Payment(Input):
    amount: str = Field(pattern=MONEY)
    mode: Literal["approve", "decline", "uncertain"]
    attempt_id: str = Field(pattern=REQUEST)


@router.post("/folios/{key}/payments")
def take_payment(key: int, b: Payment, db: DB):
    folio, r = load(db, key)
    attempt = f"add:{folio.id}:{b.attempt_id}"
    fingerprint = digest(b.model_dump_json())
    throttle(db, "pay", WRITE_LIMIT)
    p = prior(db, attempt, fingerprint)
    if not p:
        check_clear(db, r)
        paying = fils(b.amount)
        require(paying > 0, "The amount must be more than zero.", 422)
        require(
            paying <= bill_of(db, r, folio)["balance"],
            "The payment is more than the balance due.",
        )
        p = simulate(db, r, "Additional", paying, b.mode, attempt, fingerprint)
    # A repeated request may find a payment that was reversed after a failed save.
    undone = any(
        x.original_id == p.id and x.status == "Reversed" for x in transactions(db, r)
    )
    return account_view(db, r) | {"payment": "Reversed" if undone else p.status}


class Refund(Request):
    reason: str = Field(min_length=3, max_length=200)
    expected_amount: int = Field(ge=0, strict=True)  # fils shown to the receptionist


@router.post("/folios/{key}/refunds")
def refund_credit(key: int, b: Refund, db: DB):
    """Return only what was paid above the bill. The server sets the amount."""
    folio, r = load(db, key)
    # A repeated request keeps its first amount and reports the settlement state now.
    old = db.scalar(
        select(RefundRequest).where(
            RefundRequest.folio_id == folio.id, RefundRequest.request_id == b.request_id
        )
    )
    if old:
        require(
            (old.reason, old.amount) == (b.reason, b.expected_amount),
            "This request was already used for another refund.",
        )
        return refund_answer(db, r, old)
    check_clear(db, r)
    due = max(0, -bill_of(db, r, folio)["balance"])
    require(
        due == b.expected_amount,
        "The amount to refund has changed. Check the bill and confirm again.",
    )
    request = RefundRequest(
        folio_id=folio.id,
        request_id=b.request_id,
        reason=b.reason,
        amount=due,
        at=now(db),
    )
    db.add(request)
    audit(
        db,
        "refund.request" if due else "refund.not_due",
        "Folio",
        folio.id,
        detail=b.reason,
    )
    queue_refund(db, r, due, refund_key(folio, b.request_id))
    db.flush()
    # Settlement runs after this commit, so a new refund is still Pending here.
    # Reading the bill again shows the final state.
    return refund_answer(db, r, request)


class Resolution(Input):
    settled: bool = Field(strict=True)


@router.post("/payments/{key}/resolve")
def resolve(key: int, b: Resolution, db: DB):
    """Record the checked result of an uncertain transaction. No new attempt is made."""
    staff(db, DESK)
    p = db.get(PaymentTransaction, key)
    require(p, "Unknown payment.", 404)
    require(p.status == "NeedsReconciliation", "This payment needs no review.")
    r = db.get(Reservation, p.reservation_id)
    if p.kind in ("Refund", "Reversal"):
        require(b.settled, "Keep this open until the money is returned.")
        p.status = "Refunded" if p.kind == "Refund" else "Reversed"
    else:
        p.status = "Successful" if b.settled else "Failed"
        unused = not r.reference or p.attempt_id.startswith("change:")
        if b.settled and unused:
            # The booking or date change was never made, so the payment goes back.
            reverse(db, p)
    audit(db, "payment.resolve", "PaymentTransaction", p.id, outcome=p.status)
    db.flush()
    return {"status": p.status, "paid": net_paid(db, r)}
