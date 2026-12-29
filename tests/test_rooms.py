from sqlalchemy import select

from src.backend.inventory import RoomStatusHistory


def test_permissions(browser):
    assert browser().get("/api/rooms").status_code == 401
    for name in ["desk", "house"]:
        c = browser(name)
        assert len(c.get("/api/rooms").json()["rooms"]) == 6
        assert (
            c.post("/api/rooms", json={"number": "99", "type_id": 1}).status_code == 403
        )
        assert (
            c.post(
                "/api/types",
                json=dict(name="Sky", description="Nice", capacity=1, rate="20"),
            ).status_code
            == 403
        )


def test_catalog(browser, db):
    c = browser("manager")
    item = dict(name="Garden", description="Patio", capacity=2, rate="0")
    for change in [dict(capacity=0), dict(rate="-1"), dict(rate="4.0012")]:
        assert c.post("/api/types", json=item | change).status_code == 422
    t = c.post("/api/types", json=item).json()
    assert t["rate"] == "0.000"
    assert (
        c.put("/api/types/4", json=item | dict(rate="1.005")).json()["rate"] == "1.005"
    )
    room = dict(number="A1", type_id=t["id"])
    r = c.post("/api/rooms", json=room).json()
    assert c.post("/api/rooms", json=room).status_code == 409
    assert c.post("/api/rooms", json=room | dict(type_id=99)).status_code == 404
    assert not c.put("/api/rooms/7", json=room | dict(active=False)).json()["active"]
    assert c.put("/api/rooms/7", json=room | dict(active=True)).json()["active"]
    assert (
        len(
            list(
                db.scalars(
                    select(RoomStatusHistory).where(
                        RoomStatusHistory.room_id == r["id"]
                    )
                )
            )
        )
        == 3
    )
