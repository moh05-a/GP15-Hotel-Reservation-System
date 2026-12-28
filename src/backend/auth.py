import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Request, Response
from pydantic import Field
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, select

from .core import (
    DB,
    SECURE,
    STAFF_TTL,
    Base,
    Input,
    audit,
    digest,
    now,
    require,
    throttle,
    today,
)

router = APIRouter(prefix="/api")
hasher = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1)
dummy = hasher.hash(secrets.token_urlsafe())
MANAGER = "HotelManager"
DESK = "Receptionist"
HOUSE = "HousekeepingStaff"


class StaffUser(Base):
    __tablename__ = "staff_user"
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(Integer, nullable=False)
    __mapper_args__ = {"polymorphic_on": role, "polymorphic_abstract": True}


class HotelManager(StaffUser):
    __mapper_args__ = {"polymorphic_identity": MANAGER}


class Receptionist(StaffUser):
    __mapper_args__ = {"polymorphic_identity": DESK}


class HousekeepingStaff(StaffUser):
    __mapper_args__ = {"polymorphic_identity": HOUSE}


class StaffSession(Base):
    __tablename__ = "staff_session"
    id = Column(Integer, primary_key=True)
    staff_id = Column(ForeignKey("staff_user.id"), nullable=False)
    token_hash = Column(String, unique=True, nullable=False)
    created_at = Column(Integer, nullable=False)
    expires_at = Column(Integer, nullable=False)
    revoked_at = Column(Integer)


def verify(encoded, secret):
    try:
        return hasher.verify(encoded, secret)
    except (VerificationError, InvalidHashError):
        return False


def session(db):
    return db.scalar(
        select(StaffSession).where(
            StaffSession.token_hash == db.info["token"],
            StaffSession.revoked_at.is_(None),
            StaffSession.expires_at > now(db),
        )
    )


def staff(db, role=None):
    record = session(db)
    user = db.get(StaffUser, record.staff_id) if record else None
    require(user and user.is_active, "Please sign in again.", 401)
    db.info["staff"] = user.id
    require(not role or user.role == role, "Your staff role cannot do that.", 403)
    return user


def identity(user):
    return {"id": user.id, "username": user.username, "role": user.role}


class Login(Input):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


@router.get("/health")
def health(db: DB):
    db.connection().exec_driver_sql("SELECT 1")
    return {"status": "ok"}


@router.get("/context")
def context(db: DB, request: Request, response: Response):
    browser = request.cookies.get("dara_browser") or secrets.token_urlsafe(32)
    response.set_cookie(
        "dara_browser", browser, httponly=True, secure=SECURE, samesite="strict"
    )
    return {
        "authenticated": bool(session(db)),
        "csrf": digest("csrf:" + browser),
        "today": today(db),
        "now": now(db),
    }


@router.post("/auth/login")
def login(body: Login, db: DB, response: Response):
    throttle(db, "login", failures=True)
    user = db.scalar(select(StaffUser).where(StaffUser.username == body.username))
    valid = verify(user.password_hash if user else dummy, body.password)
    require(valid and user and user.is_active, "Invalid username or password.", 401)
    prior = session(db)
    if prior:
        prior.revoked_at = now(db)
    token = secrets.token_urlsafe(32)
    db.info["staff"] = user.id
    db.add(
        StaffSession(
            staff_id=user.id,
            token_hash=digest(token),
            created_at=now(db),
            expires_at=now(db) + STAFF_TTL,
        )
    )
    audit(db, "login", "StaffUser", user.id)
    response.set_cookie(
        "dara_staff",
        token,
        max_age=STAFF_TTL,
        httponly=True,
        secure=SECURE,
        samesite="strict",
    )
    return identity(user)


@router.get("/auth/me")
def me(db: DB):
    return identity(staff(db))


@router.post("/auth/logout")
def logout(db: DB, response: Response):
    record = session(db)
    if record:
        record.revoked_at = now(db)
        db.info["staff"] = record.staff_id
        audit(db, "logout", "StaffSession", record.id)
    response.delete_cookie(
        "dara_staff", httponly=True, secure=SECURE, samesite="strict"
    )
    return {"signed_out": True}


def seed(db):
    for cls, name in [
        (HotelManager, "manager"),
        (Receptionist, "desk"),
        (HousekeepingStaff, "house"),
    ]:
        if not db.scalar(select(StaffUser).where(StaffUser.username == name)):
            db.add(
                cls(
                    username=name,
                    password_hash=hasher.hash("Demo-" + name + "-15"),
                    created_at=now(db),
                )
            )
