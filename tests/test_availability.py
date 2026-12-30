from datetime import date

from sqlalchemy import func, select

from src.backend.inventory import Guest, Reservation, Room

q = dict(arrival="2030-06-10", departure="2030-06-13", party=2, type_id=3)


def test_input(browser, db):
    c = browser()
    for change in [
        dict(party=0),
        dict(departure=q["arrival"]),
        dict(arrival="2030-05-10"),
        dict(departure="bad"),
    ]:
        assert c.get("/api/availability", params=q | change).status_code == 422
    assert c.get("/api/availability", params=q | dict(party=5)).json() == []
    assert c.get("/api/availability", params=q).json()[0]["total"] == "267.000"
    assert db.scalar(select(func.count()).select_from(Reservation)) == 0
    db.get(Room, 6).operational = "OutOfOrder"
    db.commit()
    assert c.get("/api/availability", params=q).json() == []


def test_nightly_minimum(browser, db, clock):
    c = browser()
    g = Guest(name="Example", email="sample@example.org", phone="0000000000")
    db.add(g)
    db.flush()
    r = Reservation(
        guest_id=g.id,
        type_id=3,
        arrival=date(2030, 6, 11),
        departure=date(2030, 6, 12),
        party=2,
        status="Pending",
        owner="test",
        request_id="test",
        fingerprint="f",
        quote=89000,
        contact=g.email,
        created_at=clock[0],
        expires_at=clock[0] + 300,
    )
    db.add(r)
    db.commit()

    def find(**args):
        return c.get("/api/availability", params=q | args).json()

    assert not find() and find(departure="2030-06-11") and find(arrival="2030-06-12")
    clock[0] += 300
    assert find()
    r.status = "Cancelled"
    db.commit()
    assert find()
    r.reference = "TEST"
    r.code_hash = "fixture"
    r.rate = r.total = 89000
    for state in ("Confirmed", "CheckedIn"):
        r.status = state
        db.commit()
        assert not find()
    m = browser("manager")
    assert (
        m.put(
            "/api/rooms/6", json={"number": "301", "type_id": 3, "active": False}
        ).status_code
        == 409
    )
    assert (
        m.put(
            "/api/types/3",
            json=dict(name="Suite", description="D", capacity=1, rate="5"),
        ).status_code
        == 409
    )
    r.type_id = 2
    db.commit()
    assert find(type_id=2)[0]["remaining"] == 1
