"""Dashboard figures from real bookings, check-ins, check-outs and folios."""

import uuid
from datetime import datetime

from src.backend.core import ZONE
from tests.test_booking import confirm

SUITE = 6  # room 301, 89.000 JOD per night


def move(clock, day, hour):
    clock[0] = int(datetime(2030, 6, day, hour, tzinfo=ZONE).timestamp())


def figures(browser, first, last):
    res = browser("manager").get(
        "/api/dashboard/metrics",
        params=dict(start_date=f"2030-06-{first}", end_date=f"2030-06-{last}"),
    )
    assert res.status_code == 200
    return res.json()


def check_in(browser, pair):
    house = browser("house")
    ready = {"cleaning": "Inspected"}
    assert house.put(f"/api/housekeeping/{SUITE}/cleaning", json=ready).is_success
    desk = browser("desk")
    found = desk.get(f"/api/front-desk/arrivals/{pair['reference']}").json()
    res = desk.post(
        f"/api/front-desk/reservations/{found['id']}/check-in",
        json={"room_id": SUITE, "verified": True, "version": found["version"]},
    )
    assert res.status_code == 200
    return res.json()["id"]


def check_out(browser, stay, **extra):
    desk = browser("desk")
    url = f"/api/front-desk/stays/{stay}"
    due = desk.get(url).json()
    body = {
        "expected_total": due["checkout"]["total"],
        "expected_balance": due["checkout"]["balance"],
    }
    assert desk.post(url + "/check-out", json=body | extra).status_code == 200


def test_late_arrival_does_not_change_the_past(browser, clock):
    pair = confirm(browser())  # 10 to 12 June
    move(clock, 11, 9)
    assert figures(browser, 10, 11)["occupied_room_nights"] == 0
    stay = check_in(browser, pair)
    # The guest was not in the hotel on 10 June. The booked night is still charged.
    past = figures(browser, 10, 11)
    assert past["occupied_room_nights"] == 0
    assert past["recognized_revenue"] == "89.000"
    assert figures(browser, 11, 12)["occupied_room_nights"] == 1
    move(clock, 12, 11)
    assert figures(browser, 12, 13)["overdue_departures"] == 0  # not 12:00 yet
    check_out(browser, stay)
    assert figures(browser, 10, 13)["occupied_room_nights"] == 1


def test_revenue_follows_the_folio(browser, clock):
    pair = confirm(browser())
    move(clock, 10, 14)
    before = figures(browser, 10, 12)
    # The stay is already paid, but nothing is earned before check-in.
    assert before["recognized_revenue"] == "0.000"
    assert before["expected_arrivals"] == 1
    check_in(browser, pair)
    during = figures(browser, 10, 12)
    assert (during["recognized_revenue"], during["expected_arrivals"]) == ("89.000", 0)
    assert during["room_readiness"]["occupied"] == 1

    desk = browser("desk")
    account = desk.get(f"/api/billing/bookings/{pair['reference']}").json()
    folio = f"/api/billing/folios/{account['folio']['id']}"

    def charge(kind, quantity, price):
        body = dict(
            kind=kind,
            description="Test line",
            quantity=quantity,
            unit_price=price,
            request_id=uuid.uuid4().hex,
        )
        assert desk.post(folio + "/charges", json=body).is_success

    charge("Extra", 2, "2.500")
    charge("Credit", 1, "1.500")
    assert figures(browser, 10, 12)["recognized_revenue"] == "92.500"
    payment = dict(amount="5.000", mode="approve", attempt_id=uuid.uuid4().hex)
    assert desk.post(folio + "/payments", json=payment).is_success
    assert figures(browser, 10, 12)["recognized_revenue"] == "92.500"
    move(clock, 11, 9)
    assert figures(browser, 10, 12)["recognized_revenue"] == "181.500"


def test_early_and_overdue_departures(browser, clock):
    pair = confirm(browser())
    move(clock, 10, 14)
    stay = check_in(browser, pair)
    move(clock, 12, 13)
    # Still in the room after 12:00 on the departure date, so tonight is occupied too.
    late = figures(browser, 12, 13)
    assert (late["occupied_room_nights"], late["expected_departures"]) == (1, 1)
    assert late["overdue_departures"] == 1
    move(clock, 13, 9)
    # The next day the guest is not due that day, but is still shown as overdue.
    next_day = figures(browser, 13, 14)
    assert next_day["expected_departures"] == 0
    assert next_day["overdue_departures"] == 1
    move(clock, 12, 13)
    check_out(browser, stay)
    after = figures(browser, 12, 13)
    assert (after["occupied_room_nights"], after["expected_departures"]) == (0, 0)
    assert after["overdue_departures"] == 0
    assert after["room_readiness"]["dirty"] == 1


def test_manager_and_front_desk_see_a_shortage(browser):
    confirm(browser())
    today = "/api/front-desk/today"
    assert browser("desk").get(today).json()["shortages"] == []
    assert figures(browser, 10, 12)["room_shortages"] == []
    block = {"operational": "OutOfOrder", "reason": "Water leak"}
    house = browser("house")
    assert house.put(f"/api/housekeeping/{SUITE}/operation", json=block).is_success
    assert figures(browser, 10, 12)["room_shortages"] == ["Panorama Suite"]
    assert browser("desk").get(today).json()["shortages"] == ["Panorama Suite"]
    # The manager can read why the room is blocked, but cannot change it.
    manager = browser("manager")
    last = manager.get(f"/api/housekeeping/{SUITE}/history").json()["history"][0]
    assert (last["actor"], last["after"]["reason"]) == ("house", "Water leak")
    repair = {"operational": "InService"}
    url = f"/api/housekeeping/{SUITE}/operation"
    assert manager.put(url, json=repair).status_code == 403
    # The warning ends for everyone when the room returns.
    assert house.put(url, json=repair).is_success
    assert figures(browser, 10, 12)["room_shortages"] == []
    assert browser("desk").get(today).json()["shortages"] == []
