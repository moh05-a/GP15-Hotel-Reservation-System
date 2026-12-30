"""Minimum folio needed to open and close a stay. v0.8.0 adds tax, invoices and payments."""

from datetime import timedelta

from sqlalchemy import CheckConstraint, Column, Date, ForeignKey, Integer, String, select

from .core import Base, audit, now, require


class Folio(Base):
    __tablename__ = "folio"
    id = Column(Integer, primary_key=True)
    stay_id = Column(ForeignKey("stay.id"), unique=True, nullable=False)
    status = Column(String, nullable=False, default="Open")
    opened_at = Column(Integer, nullable=False)
    closed_at = Column(Integer)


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
        CheckConstraint("quantity > 0"),
        CheckConstraint("unit_price >= 0"),
    )


def folio_of(db, stay):
    return db.scalar(select(Folio).where(Folio.stay_id == stay.id))


def lines(db, folio):
    return db.scalars(
        select(FolioCharge)
        .where(FolioCharge.folio_id == folio.id)
        .order_by(FolioCharge.service_date, FolioCharge.id)
    ).all()


def subtotal(db, folio):
    return sum(line.quantity * line.unit_price for line in lines(db, folio))


def post(db, folio, kind, description, price, day, key):
    require(folio.status == "Open", "This folio is closed.")
    db.add(
        FolioCharge(
            folio_id=folio.id,
            request_id=key,
            kind=kind,
            description=description,
            quantity=1,
            unit_price=price,
            service_date=day,
            posted_at=now(db),
        )
    )


def open_folio(db, stay, reservation):
    """One accommodation line per booked night, at the booked rate."""
    require(reservation.nightly_rate is not None, "This booking has no saved rate.")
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
            reservation.nightly_rate,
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
    folio.status, folio.closed_at = "Closed", now(db)
    db.flush()
    audit(db, "folio.close", "Folio", folio.id)
    return folio
