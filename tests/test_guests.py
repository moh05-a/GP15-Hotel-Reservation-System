from datetime import date

from sqlalchemy import select

from src.backend.core import AuditEvent
from src.backend.inventory import Reservation, Stay

profile = dict(name="Noor Sample", email="noor@example.org", phone="0000000000")


def test_private_duplicates(browser):
    for client in (browser(), browser("house"), browser("manager")):
        assert client.post("/api/guests/search", json={"query": "No"}).status_code in (
            401,
            403,
        )
        assert client.post("/api/guests", json=profile).status_code in (401, 403)
    desk = browser("desk")
    a, b = [desk.post("/api/guests", json=profile).json() for _ in range(2)]
    assert a["id"] != b["id"]
    assert len(desk.post("/api/guests/search", json={"query": "noor"}).json()) == 2
    assert desk.put(
        "/api/guests/1", json=dict(phone=profile["phone"], email="new@example.org")
    ).is_success
    assert desk.get("/api/guests/2").json()["email"] == profile["email"]
    assert desk.get("/api/guests/1").json()["email"] == "new@example.org"


def test_verified_link_and_synthetic_history(browser, db, clock):
    desk = browser("desk")
    for _ in range(2):
        desk.post("/api/guests", json=profile)
    for index, state in enumerate(("CheckedOut", "Confirmed")):
        r = Reservation(
            guest_id=index + 1,
            type_id=1,
            arrival=date(2030, 6, 11),
            departure=date(2030, 6, 12),
            party=1,
            status=state,
            owner="test",
            request_id=str(index),
            fingerprint="f",
            quote=40000,
            contact="x@example.org",
            created_at=clock[0],
            expires_at=clock[0] + 300,
            reference="TEST" + str(index),
            rate=40000,
            total=40000,
            code_hash="fixture",
        )
        db.add(r)
        db.flush()
        if index == 0:
            db.add(
                Stay(
                    reservation_id=r.id,
                    room_id=1,
                    staff_id=2,
                    identity_verified=True,
                    checked_in_at=clock[0] - 86400,
                    checked_out_at=clock[0],
                    status="CheckedOut",
                )
            )
    db.commit()
    assert (
        desk.post(
            "/api/guests/1/link", json=dict(reservation_id=2, verified=False)
        ).status_code
        == 422
    )
    assert desk.post(
        "/api/guests/1/link", json=dict(reservation_id=2, verified=True)
    ).is_success
    records = desk.get("/api/guests/1").json()["reservations"]
    assert len(records) == 2 and records[-1]["stay"]["room_id"] == 1
    assert (
        "2 -> 1"
        in db.scalar(select(AuditEvent).where(AuditEvent.action == "guest.link")).detail
    )
