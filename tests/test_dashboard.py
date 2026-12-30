from datetime import date, datetime

import pytest
from sqlalchemy import func, select

from src.backend import dashboard
from src.backend.core import ZONE, AuditEvent
from src.backend.inventory import Guest, Reservation, Room, RoomStatusHistory, Stay

URL = "/api/dashboard/metrics"
JUNE = [None] + [date(2030, 6, d) for d in range(1, 31)]


def at(day, hour):
    return int(datetime(2030, 6, day, hour, tzinfo=ZONE).timestamp())


def book(db, arrival, departure, status="Confirmed", type_id=1):
    n = db.scalar(select(func.count()).select_from(Reservation))
    guest = Guest(name="Test Guest", email="t@example.com", phone="0790000000")
    db.add(guest)
    db.flush()
    r = Reservation(
        guest_id=guest.id,
        type_id=type_id,
        arrival=JUNE[arrival],
        departure=JUNE[departure],
        party=1,
        contact="{}",
        status=status,
        owner="test",
        request_id=str(n),
        fingerprint="x",
        created_at=0,
        expires_at=300,
        reference=f"REF{n}",
        code_hash="x",
        quote=80000,
        rate=40000,
        total=80000,
    )
    db.add(r)
    db.commit()
    return r


def stay(db, room, arrival, departure, left=None):
    """left is a (day, hour) pair for a guest who has checked out."""
    status = "CheckedOut" if left else "CheckedIn"
    db.add(
        Stay(
            reservation_id=book(db, arrival, departure, status).id,
            room_id=room,
            staff_id=1,
            identity_verified=True,
            checked_in_at=at(arrival, 15),
            checked_out_at=at(*left) if left else None,
            status=status,
        )
    )
    db.commit()


def get(browser, start=None, end=None):
    params = {}
    if start:
        params["start_date"] = JUNE[start].isoformat()
    if end:
        params["end_date"] = JUNE[end].isoformat()
    res = browser("manager").get(URL, params=params)
    assert res.status_code == 200, res.text
    return res.json()


def block(browser, *rooms):
    c = browser("house")
    for room in rooms:
        res = c.put(
            f"/api/housekeeping/{room}/operation",
            json={"operational": "OutOfOrder", "reason": "Repair"},
        )
        assert res.status_code == 200


def test_manager_only(browser):
    bad = {"start_date": "wrong"}
    for name, code in [(None, 401), ("desk", 403), ("house", 403)]:
        # The role is refused before the dates are even read.
        for params in [{}, bad]:
            res = browser(name).get(URL, params=params)
            assert res.status_code == code and set(res.json()) == {"detail"}


@pytest.mark.parametrize(
    "start,end",
    [
        ("2030-06-02", "2030-06-02"),
        ("2030-06-03", "2030-06-02"),
        ("June", "2030-06-02"),
        ("2030-02-30", "2030-03-02"),
        ("2030-01-01", "2031-06-01"),
        ("20300601", "20300602"),
        ("9999-12-31", "9999-12-31"),
        ("9999-12-31", None),
    ],
)
def test_invalid_periods(browser, start, end):
    params = {"start_date": start} | ({"end_date": end} if end else {})
    res = browser("manager").get(URL, params=params)
    assert res.status_code == 400


def test_default_is_the_hotel_day(browser, clock):
    d = get(browser)
    assert (d["start_date"], d["end_date"]) == ("2030-06-01", "2030-06-02")
    # 00:30 on 2 June in Amman is still 1 June in UTC.
    clock[0] = int(datetime(2030, 6, 2, 0, 30, tzinfo=ZONE).timestamp())
    assert get(browser)["start_date"] == "2030-06-02"


def test_agreed_occupancy_example(browser, db, clock):
    """Two usable rooms over two nights, one of them occupied on both: 2 / 4 = 50%."""
    block(browser, 3, 4, 5, 6)
    stay(db, 1, 1, 3, left=(3, 11))
    clock[0] = at(3, 12)
    d = get(browser, 1, 3)
    assert (d["occupied_room_nights"], d["eligible_room_nights"]) == (2, 4)
    assert d["occupancy_rate"] == 50.0
    # The departure date itself is not an occupied night.
    assert get(browser, 3, 4)["occupied_room_nights"] == 0


def test_history_decides_past_capacity(browser, db, clock):
    # Room 6 is blocked on 2 June and returns on 4 June. Room 5 is deactivated on 3 June.
    clock[0] = at(2, 9)
    block(browser, 6)
    clock[0] = at(3, 9)
    room = db.get(Room, 5)
    res = browser("manager").put(
        "/api/rooms/5",
        json=dict(number=room.number, type_id=room.type_id, active=False),
    )
    assert res.status_code == 200
    clock[0] = at(4, 9)
    res = browser("house").put(
        "/api/housekeeping/6/operation", json={"operational": "InService"}
    )
    assert res.status_code == 200
    clock[0] = at(5, 9)
    usable = [get(browser, d, d + 1)["eligible_room_nights"] for d in range(1, 5)]
    assert usable == [6, 5, 4, 5]
    assert get(browser, 1, 5)["eligible_room_nights"] == sum(usable)


def test_no_capacity_is_unavailable(browser):
    # The hotel has no room records before 1 June.
    may = dict(start_date="2030-05-01", end_date="2030-05-03")
    d = browser("manager").get(URL, params=may).json()
    assert d["occupancy_rate"] is None and d["eligible_room_nights"] == 0
    # Future nights have not happened, so they are not measured.
    assert get(browser, 10, 12)["occupancy_rate"] is None
    block(browser, 1, 2, 3, 4, 5, 6)
    assert get(browser)["occupancy_rate"] is None


def test_stays_crossing_the_period(browser, db, clock):
    stay(db, 1, 1, 6, left=(4, 10))  # leaves early: nights 1, 2, 3
    stay(db, 2, 2, 3)  # overdue and still in the room: nights 2 to 5
    stay(db, 3, 4, 8)  # in the hotel: nights 4 and 5 have started
    clock[0] = at(5, 9)
    per_night = [get(browser, d, d + 1)["occupied_room_nights"] for d in range(1, 7)]
    assert per_night == [1, 2, 2, 2, 2, 0]
    assert get(browser, 1, 9)["occupied_room_nights"] == sum(per_night)
    # Two stays in one room on one date never count the room twice.
    stay(db, 1, 3, 5, left=(5, 8))
    assert get(browser, 3, 4)["occupied_room_nights"] == 2


def test_arrivals_and_departures(browser, db, clock):
    book(db, 1, 3)
    book(db, 2, 4)
    book(db, 1, 3, status="Cancelled")
    stay(db, 1, 1, 2)
    stay(db, 2, 1, 3)
    d = get(browser)
    assert (d["expected_arrivals"], d["expected_departures"]) == (1, 0)
    d = get(browser, 1, 3)
    assert (d["expected_arrivals"], d["expected_departures"]) == (2, 1)
    # At noon on 2 June the first booking becomes a no-show.
    clock[0] = at(2, 12)
    assert get(browser, 1, 3)["expected_arrivals"] == 1


def test_readiness_counts_each_active_room_once(browser, db):
    before = get(browser)["room_readiness"]
    assert before == dict(inspected=0, clean=6, dirty=0, occupied=0, out_of_order=0)
    c = browser("house")
    c.put("/api/housekeeping/1/cleaning", json={"cleaning": "Inspected"})
    c.put("/api/housekeeping/2/cleaning", json={"cleaning": "Dirty"})
    block(browser, 3)
    stay(db, 4, 1, 3)
    room = db.get(Room, 5)
    room.active = False
    db.commit()
    expected = dict(inspected=1, clean=1, dirty=1, occupied=1, out_of_order=1)
    # The same counts are shown whatever period is chosen.
    assert get(browser)["room_readiness"] == expected
    assert get(browser, 20, 22)["room_readiness"] == expected


def test_revenue_without_charges(browser):
    assert get(browser)["recognized_revenue"] == "0.000"
    # A period that has not started has no measured revenue.
    assert get(browser, 10, 12)["recognized_revenue"] is None


def test_revenue_from_folio_lines(browser, clock, monkeypatch):
    """Agreed example: 2 nights at 40.000 and 2 extras at 2.500 give 85.000."""
    lines = [
        (1, "Accommodation", 40000),
        (2, "Accommodation", 40000),
        (2, "Extra", 5000),
        (3, "Credit", 1500),
        (4, "Accommodation", 40000),  # posted at check-in, not earned yet
    ]
    monkeypatch.setattr(
        dashboard,
        "earned_lines",
        lambda db, start, end: [
            (kind, amount) for d, kind, amount in lines if start <= JUNE[d] < end
        ],
    )
    clock[0] = at(3, 9)
    assert get(browser, 1, 3)["recognized_revenue"] == "85.000"
    assert get(browser, 2, 3)["recognized_revenue"] == "45.000"
    assert get(browser, 3, 4)["recognized_revenue"] == "-1.500"
    # The line dated 4 June is left out until that night arrives.
    assert get(browser, 1, 9)["recognized_revenue"] == "83.500"
    clock[0] = at(4, 9)
    assert get(browser, 1, 9)["recognized_revenue"] == "123.500"


def test_dashboard_changes_nothing(browser, db):
    c = browser("manager")
    count = [
        db.scalar(select(func.count()).select_from(t))
        for t in (AuditEvent, RoomStatusHistory)
    ]
    c.get(URL)
    db.rollback()
    assert count == [
        db.scalar(select(func.count()).select_from(t))
        for t in (AuditEvent, RoomStatusHistory)
    ]
