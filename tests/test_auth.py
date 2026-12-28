import pytest
from sqlalchemy import select

from src.backend.auth import (
    HotelManager,
    HousekeepingStaff,
    Receptionist,
    StaffSession,
    StaffUser,
)
from src.backend.core import STAFF_TTL


@pytest.mark.parametrize(
    "name,cls",
    [("manager", HotelManager), ("desk", Receptionist), ("house", HousekeepingStaff)],
)
def test_auth(browser, db, name, cls):
    c = browser(name)
    assert c.get("/api/health").json() == {"status": "ok"}
    assert c.get("/api/auth/me").json()["role"] == cls.__name__
    user = db.scalar(select(StaffUser).where(StaffUser.username == name))
    assert isinstance(user, cls) and user.password_hash.startswith("$argon2id$")
    token = c.cookies.get("dara_staff")
    assert db.scalar(select(StaffSession)).token_hash != token
    assert c.post("/api/auth/logout").is_success
    c.cookies.set("dara_staff", token)
    assert c.get("/api/auth/me").status_code == 401


def test_forgery_and_expiry(browser, clock):
    c = browser("desk")
    assert c.post("/api/auth/logout", headers={"X-CSRF": "wrong"}).status_code == 403
    assert (
        c.post("/api/auth/logout", headers={"Sec-Fetch-Site": "cross-site"}).status_code
        == 403
    )
    clock[0] += STAFF_TTL
    assert c.get("/api/auth/me").status_code == 401


def test_inactive_and_throttle(browser, db, clock):
    c = browser("desk")
    db.scalar(select(StaffUser).where(StaffUser.username == "desk")).is_active = False
    db.commit()
    assert c.get("/api/auth/me").status_code == 401
    for index in range(6):
        r = c.post(
            "/api/auth/login",
            json={
                "username": "desk",
                "password": "Demo-desk-15" if index == 0 else "invalid",
            },
        )
        assert r.status_code == (429 if index == 5 else 401)
    clock[0] += 60
    assert c.post(
        "/api/auth/login", json={"username": "manager", "password": "Demo-manager-15"}
    ).is_success


def test_cookies_and_sanitized_validation(browser):
    c = browser()
    bad = c.post("/api/auth/login", json={"password": "sensitive"})
    assert bad.status_code == 422 and "sensitive" not in bad.text
    r = c.post(
        "/api/auth/login", json={"username": "house", "password": "Demo-house-15"}
    )
    assert (
        "HttpOnly" in r.headers["set-cookie"]
        and "samesite=strict" in r.headers["set-cookie"].lower()
    )
