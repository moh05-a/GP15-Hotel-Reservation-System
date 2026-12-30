from tests.test_booking import confirm


def test_full_journey(browser):
    desk = browser("desk")
    manager = browser("manager")
    guest = browser()
    criteria = dict(type_id=3, arrival="2030-06-10", departure="2030-06-12", party=2)

    def search():
        return guest.get("/api/availability", params=criteria).json()

    assert search()[0]["remaining"] == 1
    pair = confirm(guest)
    assert search() == []
    assert manager.put(
        "/api/types/3",
        json=dict(name="Suite", description="Updated", capacity=4, rate="180"),
    ).is_success
    data = guest.post("/api/bookings/view", json=pair).json()
    assert data["total"] == "178.000"
    records = desk.post("/api/guests/search", json={"query": pair["reference"]}).json()
    assert len(records) == 1
    assert guest.post(
        "/api/bookings/cancel",
        json=pair | dict(version=data["version"], request_id="cancel-id"),
    ).is_success
    assert search()[0]["rate"] == "180.000"
