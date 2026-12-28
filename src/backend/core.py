"""One synchronous unit of work per API operation. All timestamps are UTC epoch seconds."""

import hashlib
import os
import secrets
import time
from collections import deque
from contextlib import contextmanager, nullcontext
from datetime import datetime
from pathlib import Path
from threading import Condition
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
    delete,
    event,
    func,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Session

ROOT = Path(__file__).resolve().parents[2]
ZONE = ZoneInfo(os.getenv("HOTEL_ZONE", "Asia/Amman"))
SECURE = os.getenv("HOTEL_SECURE", "0") == "1"
STAFF_TTL = int(os.getenv("HOTEL_SESSION_MINUTES", "480")) * 60
LIMIT = int(os.getenv("HOTEL_FAILURE_LIMIT", "5"))
WRITE_LIMIT = int(os.getenv("HOTEL_WRITE_LIMIT", "30"))


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Base(DeclarativeBase):
    pass


class AuditEvent(Base):
    __tablename__ = "audit_event"
    id = Column(Integer, primary_key=True)
    at = Column(Integer, nullable=False)
    actor_type = Column(String, nullable=False)
    staff_id = Column(ForeignKey("staff_user.id"))
    action = Column(String, nullable=False)
    target_type = Column(String, nullable=False)
    target_id = Column(String, nullable=False)
    outcome = Column(String, nullable=False)
    request_id = Column(String)
    detail = Column(String)
    __table_args__ = (
        UniqueConstraint("target_type", "target_id", "action", "request_id"),
    )


class Attempt(Base):
    __tablename__ = "rate_attempt"
    id = Column(Integer, primary_key=True)
    bucket = Column(String, index=True)
    at = Column(Integer, index=True)


def connect(path):
    path = Path(path).resolve()
    path.parent.mkdir(exist_ok=True, parents=True)
    engine = create_engine(
        "sqlite:///" + path.as_posix(),
        connect_args={"check_same_thread": False, "timeout": 15},
    )

    @event.listens_for(engine, "connect")
    def sqlite_setup(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=15000")

    return engine


def unix():
    return int(time.time())


def now(db):
    return db.info["clock"]()


def today(db):
    return datetime.fromtimestamp(now(db), ZONE).date()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def require(ok, message, status=409):
    if not ok:
        raise HTTPException(status, message)


def audit(
    db, action, kind, target, *, outcome="OK", key=None, detail=None, system=False
):
    staff = None if system else db.info.get("staff")
    db.add(
        AuditEvent(
            at=now(db),
            actor_type="SYSTEM" if system else ("STAFF" if staff else "GUEST"),
            staff_id=staff,
            action=action,
            target_type=kind,
            target_id=str(target),
            outcome=outcome,
            request_id=key,
            detail=detail,
        )
    )


def throttle(db, group, limit=LIMIT, *, failures=False):
    # Failure counters are written after the business savepoint is rolled back.
    bucket = digest(group + "|" + db.info["ip"])
    count = db.scalar(
        select(func.count())
        .select_from(Attempt)
        .where(Attempt.bucket == bucket, Attempt.at > now(db) - 60)
    )
    require(count < limit, "Too many attempts. Wait one minute.", 429)
    if failures:
        db.info["guess"] = bucket
    else:
        db.info["rate"] = bucket
        db.add(Attempt(bucket=bucket, at=now(db)))


class WriteQueue:
    """Fair local scheduling for this demo. SQLite still enforces the actual cross-process lock."""

    def __init__(self):
        self.waiters = deque()
        self.changed = Condition()

    @contextmanager
    def enter(self):
        token = object()
        with self.changed:
            require(len(self.waiters) < 12, "Busy. Please retry shortly.", 503)
            self.waiters.append(token)
        try:
            with self.changed:
                require(
                    self.changed.wait_for(lambda: self.waiters[0] is token, timeout=10),
                    "Write queue timeout.",
                    503,
                )
            yield
        finally:
            with self.changed:
                self.waiters.remove(token)
                self.changed.notify_all()


def unit(request: Request):
    app = request.app.state
    write = request.method not in ("GET", "HEAD")
    device = request.cookies.get("dara_browser", "")
    if write:
        require(
            device
            and secrets.compare_digest(
                request.headers.get("X-CSRF", "").encode(),
                digest("csrf:" + device).encode(),
            )
            and request.headers.get("sec-fetch-site", "same-origin")
            in ("same-origin", "none"),
            "Refresh this tab before trying again.",
            403,
        )
    meta = dict(
        clock=app.clock,
        app=app,
        owner=digest(device) if device else None,
        ip=request.client.host if request.client else "local",
        token=digest(request.cookies.get("dara_staff", "")),
    )
    with (
        app.writes.enter() if write else nullcontext(),
        Session(app.engine, expire_on_commit=False, info=meta) as db,
    ):
        db.connection().exec_driver_sql("BEGIN IMMEDIATE" if write else "BEGIN")
        if write:
            db.execute(delete(Attempt).where(Attempt.at <= now(db) - 60))
            for hook in app.before_write:
                hook(db)
            db.flush()
        try:
            with db.begin_nested():
                yield db
        except HTTPException as exc:
            if write:
                if db.info.get("guess"):
                    db.add(Attempt(bucket=db.info["guess"], at=now(db)))
                if db.info.get("rate"):
                    db.add(Attempt(bucket=db.info["rate"], at=now(db)))
                audit(
                    db,
                    request.url.path,
                    "Request",
                    secrets.token_hex(8),
                    outcome=str(exc.status_code),
                )
                db.commit()
            raise
        except Exception:
            db.rollback()
            if "recover" in db.info:
                db.info["recover"](app)
            raise
        else:
            try:
                if db.info.get("debit") and app.before_commit:
                    app.before_commit()
                db.commit()
            except Exception:
                db.rollback()
                if "recover" in db.info:
                    db.info["recover"](app)
                raise
            if db.info.get("after"):
                db.info["after"](app)


DB = Annotated[Session, Depends(unit, scope="function")]
