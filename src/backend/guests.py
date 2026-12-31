from fastapi import APIRouter
from pydantic import Field, StrictBool
from sqlalchemy import or_, select

from .auth import DESK, staff
from .core import DB, Input, audit, require
from .inventory import Guest, Reservation, Room, Stay

router = APIRouter(prefix="/api/guests")


class Contact(Input):
    phone: str = Field(pattern=r"^\+?[0-9]{7,15}$")
    email: str = Field(max_length=150, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Profile(Contact):
    name: str = Field(min_length=2, max_length=120)


class Match(Input):
    verified: StrictBool
    reservation_id: int = Field(gt=0, strict=True)


def public_fields(g):
    return dict(id=g.id, name=g.name, email=g.email, phone=g.phone)


def new_guest(db, data):
    g = Guest(**data.model_dump())
    db.add(g)
    db.flush()
    audit(db, "guest.create", "Guest", g.id)
    return g


@router.post("")
def create(b: Profile, db: DB):
    staff(db, DESK)
    return public_fields(new_guest(db, b))


class Search(Input):
    query: str = Field(min_length=2, max_length=120)


@router.post("/search")
def search(b: Search, db: DB):
    staff(db, DESK)
    term = b.query
    ids = select(Reservation.guest_id).where(Reservation.reference == term.upper())
    q = (
        select(Guest)
        .where(
            or_(
                Guest.name.icontains(term, autoescape=True),
                Guest.phone.contains(term, autoescape=True),
                Guest.email.icontains(term, autoescape=True),
                Guest.id.in_(ids),
            )
        )
        .order_by(Guest.id.desc())
        .limit(40)
    )
    return [public_fields(g) for g in db.scalars(q)]


@router.get("/{key}")
def view(key: int, db: DB):
    staff(db, DESK)
    guest = db.get(Guest, key)
    require(guest, "Unknown guest.", 404)
    reservations = []
    for r, s in db.execute(
        select(Reservation, Stay)
        .outerjoin(Stay)
        .where(Reservation.guest_id == key)
        .order_by(Reservation.id.desc())
    ):
        reservations.append(
            dict(
                id=r.id,
                reference=r.reference,
                status=r.status,
                arrival=r.arrival,
                departure=r.departure,
                stay=dict(
                    room_id=s.room_id,
                    room=db.get(Room, s.room_id).number,
                    status=s.status,
                    arrival=s.checked_in_at,
                    departure=s.checked_out_at,
                )
                if s
                else None,
            )
        )
    return public_fields(guest) | {"reservations": reservations}


@router.put("/{key}")
def update(key: int, b: Contact, db: DB):
    staff(db, DESK)
    g = db.get(Guest, key)
    require(g, "Unknown guest.", 404)
    g.email, g.phone = b.email, b.phone
    audit(db, "guest.contact", "Guest", key)
    return public_fields(g)


@router.post("/{key}/link")
def link(key: int, b: Match, db: DB):
    staff(db, DESK)
    require(b.verified, "Verify identity before linking.", 422)
    r = db.get(Reservation, b.reservation_id)
    require(r and db.get(Guest, key), "Unknown reservation or guest.", 404)
    require(r.status == "Confirmed", "Only confirmed bookings can be linked.")
    old = r.guest_id
    require(old != key, "Already linked.")
    r.guest_id = key
    audit(db, "guest.link", "Reservation", r.id, detail=f"guest {old} -> {key}")
    return {"linked": True, "guest_id": key}
