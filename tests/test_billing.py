import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from src.backend import billing, payments
from src.backend.billing import FolioCharge, Invoice, earned_lines
from src.backend.core import ZONE, AuditEvent
from src.backend.demo import add_bookings
from src.backend.inventory import Reservation, Room
from src.backend.payments import PaymentTransaction, record

URL = "/api/billing"
# DEMO-TODAY: two nights at 40.000 JOD, booking payment 80.000 JOD, arrival 1 June 2030.
# With 16% tax the bill is 80.000 + 12.800 = 92.800, so 12.800 is due.


def move(clock, day, hour, minute=0):
    clock[0] = int(datetime(2030, 6, day, hour, minute, tzinfo=ZONE).timestamp())


def booking(db, reference="DEMO-TODAY"):
    return db.scalar(select(Reservation).where(Reservation.reference == reference))


def rows(db, kind=None):
    db.expire_all()
    found = db.scalars(
        select(PaymentTransaction)
        .where(PaymentTransaction.reservation_id == booking(db).id)
        .order_by(PaymentTransaction.id)
    )
    return [p for p in found if kind in (None, p.kind)]


def check_in(c, db):
    room = db.scalar(select(Room).where(Room.number == "101"))
    r = c.post(
        f"/api/front-desk/reservations/{booking(db).id}/check-in",
        json={"room_id": room.id, "verified": True, "version": booking(db).version},
    )
    assert r.status_code == 200, r.text
    return r.json()["id"]


def account(c, reference="DEMO-TODAY"):
    return c.get(f"{URL}/bookings/{reference}").json()


def charge(c, key, price="2.500", quantity=2, kind="Extra", request="charge-0001"):
    return c.post(
        f"{URL}/folios/{key}/charges",
        json=dict(
            kind=kind,
            description="Breakfast",
            quantity=quantity,
            unit_price=price,
            request_id=request,
        ),
    )


def pay(c, key, value, mode="approve", attempt="attempt-0001"):
    return c.post(
        f"{URL}/folios/{key}/payments",
        json=dict(amount=value, mode=mode, attempt_id=attempt),
    )


def refund(c, key, expected=0, request="refund-0001", reason="Service not delivered"):
    return c.post(
        f"{URL}/folios/{key}/refunds",
        json=dict(reason=reason, request_id=request, expected_amount=expected),
    )


def invoice(c, key, request="invoice-0001"):
    return c.post(f"{URL}/folios/{key}/invoices", json={"request_id": request})


@pytest.fixture(autouse=True)
def setup(db, clock, monkeypatch):
    monkeypatch.setattr(billing, "TAX", Decimal(16))
    add_bookings(db)
    db.commit()
    move(clock, 1, 14)


@pytest.fixture
def desk(browser):
    return browser("desk")


@pytest.fixture
def folio(desk, db):
    check_in(desk, db)
    return account(desk)["folio"]["id"]


@pytest.mark.parametrize("role,code", [(None, 401), ("manager", 403), ("house", 403)])
def test_only_reception(browser, desk, db, folio, role, code):
    issued = invoice(desk, folio).json()["id"]
    c = browser(role)
    for path in ("", "/bookings/DEMO-TODAY", f"/invoices/{issued}"):
        assert c.get(URL + path).status_code == code
    payment = rows(db)[0].id
    for reply in (
        charge(c, folio),
        pay(c, folio, "1"),
        refund(c, folio),
        invoice(c, folio, "invoice-0002"),
        c.post(f"{URL}/payments/{payment}/resolve", json={"settled": True}),
    ):
        assert reply.status_code == code
    assert len(rows(db)) == 1


def test_booking_payment_is_counted_once(desk, folio):
    seen = account(desk)
    bill = seen["folio"]
    assert [x["amount"] for x in bill["lines"]] == [40000, 40000]
    assert (bill["subtotal"], bill["tax"], bill["total"]) == (80000, 12800, 92800)
    assert (bill["paid"], bill["balance"]) == (80000, 12800)
    assert [(p["kind"], p["status"]) for p in seen["payments"]] == [
        ("Booking", "Successful")
    ]


def test_worked_example(desk, db):
    """billing_rules.md, section 10. Every figure comes from that table."""
    r = booking(db)
    r.departure, r.rate, r.total = r.arrival + timedelta(days=3), 50000, 150000
    db.scalar(
        select(PaymentTransaction).where(PaymentTransaction.reservation_id == r.id)
    ).amount = 150000
    db.commit()
    check_in(desk, db)
    key = account(desk)["folio"]["id"]
    bill = charge(desk, key, "7.500", 3).json()["folio"]
    assert (bill["subtotal"], bill["tax"], bill["total"]) == (172500, 27600, 200100)
    assert (bill["paid"], bill["balance"]) == (150000, 50100)


def test_rounding_half_up(monkeypatch):
    monkeypatch.setattr(billing, "TAX", Decimal(5))
    # 0.5, 1.5 and 2.5 fils go up. 0.45 goes down.
    assert [billing.tax_on(x) for x in (10, 30, 50, 9, 0)] == [1, 2, 3, 0, 0]
    monkeypatch.setattr(billing, "TAX", Decimal("7.5"))
    assert billing.tax_on(100000) == 7500
    monkeypatch.setattr(billing, "TAX", Decimal(0))
    assert billing.tax_on(100000) == 0


def test_charge_is_added_once(desk, db, folio):
    assert charge(desk, folio).status_code == 200
    again = charge(desk, folio).json()["folio"]
    assert again["subtotal"] == 85000 and len(again["lines"]) == 3
    assert charge(desk, folio, price="3").status_code == 409  # same key, new content
    extra = db.scalar(select(FolioCharge).where(FolioCharge.kind == "Extra"))
    assert (extra.quantity, extra.unit_price) == (2, 2500)
    events = db.scalars(
        select(AuditEvent).where(AuditEvent.action == "folio.charge")
    ).all()
    assert len(events) == 1 and events[0].staff_id


@pytest.mark.parametrize(
    "price,quantity",
    [("0", 1), ("-1", 1), ("1.2345", 1), ("abc", 1), ("1", 0), ("1", -2), ("1", 1.5)],
)
def test_invalid_charges(desk, folio, price, quantity):
    assert charge(desk, folio, price, quantity).status_code == 422
    assert account(desk)["folio"]["subtotal"] == 80000


def test_credit_lowers_the_bill(desk, folio):
    bill = charge(desk, folio, "10", 1, "Credit").json()["folio"]
    # 70.000 + 11.200 = 81.200
    assert (bill["subtotal"], bill["total"], bill["balance"]) == (70000, 81200, 1200)
    r = charge(desk, folio, "70.001", 1, "Credit", "charge-0002")
    assert r.status_code == 409


def test_issued_invoice_never_changes(desk, db, folio, monkeypatch):
    charge(desk, folio)
    first = invoice(desk, folio).json()
    # 85.000 x 16% = 13.600
    assert (first["subtotal"], first["tax"], first["total"]) == (85000, 13600, 98600)
    assert (first["paid"], first["balance"]) == (80000, 18600)
    assert first["number"] == "INV-000001" and first["reference"] == "DEMO-TODAY"
    assert first["guest"] == "Lina Example" and first["room"] == "101"
    assert sum(x["amount"] for x in first["lines"]) == first["subtotal"]
    assert invoice(desk, folio).json()["number"] == "INV-000001"  # repeated request

    charge(desk, folio, "10", 1, request="charge-0002")
    monkeypatch.setattr(billing, "TAX", Decimal(20))
    kept = desk.get(f"{URL}/invoices/{first['id']}").json()
    assert kept == first
    second = invoice(desk, folio, "invoice-0002").json()
    assert (second["number"], second["total"]) == ("INV-000002", 114000)
    assert db.scalar(select(func.count()).select_from(Invoice)) == 2
    assert "code_hash" not in json.dumps(second)
    # A later payment changes only the current balance, not the issued figures.
    pay(desk, folio, "4")
    after = desk.get(f"{URL}/invoices/{first['id']}").json()
    assert after == first | {"balance_now": 14600}


def test_additional_payment(desk, db, folio):
    assert pay(desk, folio, "0").status_code == 422
    assert pay(desk, folio, "12.801").status_code == 409  # more than the balance
    part = pay(desk, folio, "2.800").json()
    assert part["payment"] == "Successful" and part["folio"]["balance"] == 10000
    assert pay(desk, folio, "2.800").json()["folio"]["balance"] == 10000  # repeated
    assert pay(desk, folio, "3", attempt="attempt-0001").status_code == 409
    done = pay(desk, folio, "10", attempt="attempt-0002").json()
    assert done["folio"]["balance"] == 0
    assert [p.amount for p in rows(db, "Additional")] == [2800, 10000]


def test_declined_payment_is_kept(desk, db, folio):
    r = pay(desk, folio, "12.8", "decline").json()
    assert r["payment"] == "Failed" and r["folio"]["balance"] == 12800
    assert [p.status for p in rows(db, "Additional")] == ["Failed"]
    r = pay(desk, folio, "12.8", attempt="attempt-0002").json()
    assert r["folio"]["balance"] == 0


def test_simultaneous_payments(browser, desk, folio):
    clients = [desk, browser("desk")]
    with ThreadPoolExecutor(2) as pool:
        replies = pool.map(
            lambda n: pay(clients[n], folio, "12.8", attempt=f"attempt-000{n}"),
            range(2),
        )
        assert sorted(x.status_code for x in replies) == [200, 409]
    assert account(desk)["folio"]["balance"] == 0


def test_failed_commit_is_reversed(desk, app, db, folio):
    def broken():
        raise RuntimeError("simulated failure")

    app.state.before_commit = broken
    assert pay(desk, folio, "12.8").status_code == 503
    app.state.before_commit = None
    debit, reversal = rows(db)[1:]
    assert (debit.kind, debit.status) == ("Additional", "Successful")
    assert (reversal.kind, reversal.status) == ("Reversal", "Reversed")
    assert reversal.original_id == debit.id
    again = pay(desk, folio, "12.8").json()  # the same attempt is not charged again
    assert again["payment"] == "Reversed" and again["folio"]["balance"] == 12800
    again = pay(desk, folio, "12.8", attempt="attempt-0002").json()
    assert again["payment"] == "Successful" and again["folio"]["balance"] == 0


@pytest.mark.parametrize(
    "settled,status,balance", [(True, "Successful", 0), (False, "Failed", 12800)]
)
def test_uncertain_payment(desk, db, folio, settled, status, balance):
    r = pay(desk, folio, "12.8", "uncertain").json()
    assert r["payment"] == "NeedsReconciliation" and r["folio"]["balance"] == 12800
    # Nothing else can be charged or refunded until the result is known.
    assert pay(desk, folio, "1", attempt="attempt-0002").status_code == 409
    assert refund(desk, folio).status_code == 409
    waiting = desk.get(URL).json()["review"]
    assert [(p["reference"], p["amount"]) for p in waiting] == [("DEMO-TODAY", 12800)]
    url = f"{URL}/payments/{waiting[0]['id']}/resolve"
    assert desk.post(url, json={"settled": settled}).json()["status"] == status
    assert account(desk)["folio"]["balance"] == balance
    assert len(rows(db, "Additional")) == 1  # the same attempt, not a new one
    assert desk.post(url, json={"settled": settled}).status_code == 409
    event = db.scalar(select(AuditEvent).where(AuditEvent.action == "payment.resolve"))
    assert event.outcome == status and event.staff_id


def test_late_booking_payment_goes_back(desk, db, clock):
    """An uncertain payment that settles after the hold ended cannot buy the booking."""
    hold = Reservation(
        guest_id=booking(db).guest_id,
        contact="guest@example.com",
        type_id=1,
        arrival=date(2030, 6, 10),
        departure=date(2030, 6, 11),
        party=1,
        status="Expired",
        owner="test",
        request_id="late-hold",
        fingerprint="f",
        created_at=clock[0] - 600,
        expires_at=clock[0] - 300,
        quote=40000,
    )
    db.add(hold)
    db.flush()
    p = record(
        db, hold.id, "Booking", 40000, "NeedsReconciliation", "late-pay", "late-pay"
    )
    db.commit()
    r = desk.post(f"{URL}/payments/{p.id}/resolve", json={"settled": True}).json()
    assert r == {"status": "Successful", "paid": 0}
    back = db.scalar(
        select(PaymentTransaction).where(PaymentTransaction.original_id == p.id)
    )
    assert (back.kind, back.status, back.amount) == ("Reversal", "Reversed", 40000)
    db.expire_all()
    assert db.get(Reservation, hold.id).status == "Expired"


def test_refund_only_returns_the_extra(desk, db, folio):
    none = refund(desk, folio).json()
    assert none["refund"] == 0 and not rows(db, "Refund")
    assert db.scalar(select(AuditEvent).where(AuditEvent.action == "refund.not_due"))
    pay(desk, folio, "12.8")
    charge(desk, folio, "75", 1, "Credit")
    # Bill: 5.000 + 0.800 = 5.800. Paid: 92.800. Refund: 87.000 over two debits.
    r = refund(desk, folio, 87000, "refund-0002").json()
    assert [x["status"] for x in account(desk)["folio"]["refunds"]] == [
        "NotDue",
        "Refunded",
    ]
    assert r["refund"] == 87000
    assert [(p.amount, p.status) for p in rows(db, "Refund")] == [
        (80000, "Refunded"),
        (7000, "Refunded"),
    ]
    assert len({p.original_id for p in rows(db, "Refund")}) == 2
    again = refund(desk, folio, 87000, "refund-0002").json()
    assert again["refund"] == 87000  # repeated
    assert refund(desk, folio, 0, "refund-0003").json()["refund"] == 0
    assert len(rows(db, "Refund")) == 2
    assert account(desk)["folio"]["balance"] == 0


def test_repeated_zero_refund_stays_zero(desk, db, folio):
    pay(desk, folio, "12.8")
    assert refund(desk, folio).json()["refund"] == 0
    charge(desk, folio, "20", 1, "Credit")  # now 20.000 + 3.200 tax is due back
    assert refund(desk, folio).json()["refund"] == 0
    assert not rows(db, "Refund")
    assert refund(desk, folio, 23200, "refund-0002").json()["refund"] == 23200
    assert refund(desk, folio, 23200, "refund-0002").json()["refund"] == 23200
    assert [p.amount for p in rows(db, "Refund")] == [23200]


def test_refund_request_cannot_be_reused(desk, db, folio):
    pay(desk, folio, "12.8")
    charge(desk, folio, "10", 1, "Credit")
    assert refund(desk, folio, 11600).status_code == 200
    for changed in (
        refund(desk, folio, 11600, reason="Another reason"),
        refund(desk, folio, 11601),
    ):
        assert changed.status_code == 409 and "already used" in changed.json()["detail"]
    assert [p.amount for p in rows(db, "Refund")] == [11600]


def test_refund_must_match_what_was_shown(browser, desk, db, folio):
    pay(desk, folio, "12.8")
    charge(desk, folio, "10", 1, "Credit")
    shown = -account(desk)["folio"]["balance"]
    charge(browser("desk"), folio, "10", 1, "Credit", "charge-0002")  # a colleague
    late = refund(desk, folio, shown)
    assert late.status_code == 409 and "has changed" in late.json()["detail"]
    assert not rows(db, "Refund")
    # The refused request was not used up. The new amount can be confirmed.
    assert (shown, refund(desk, folio, 23200).json()["refund"]) == (11600, 23200)


def test_simultaneous_refunds(browser, desk, db, folio):
    pay(desk, folio, "12.8")
    charge(desk, folio, "10", 1, "Credit")
    clients = [desk, browser("desk")]
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda c: refund(c, folio, 11600), clients))
    assert [x.json()["refund"] for x in replies] == [11600, 11600]
    assert [p.amount for p in rows(db, "Refund")] == [11600]


def test_failed_settlement_is_not_reported_as_refunded(
    desk, app, db, folio, monkeypatch
):
    pay(desk, folio, "12.8")
    charge(desk, folio, "75", 1, "Credit")  # 87.000 back, over two debits
    settle = payments.settle

    def interrupt(app, ids=None):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(payments, "settle", interrupt)
    assert refund(desk, folio, 87000).status_code == 503
    for _ in range(2):
        again = refund(desk, folio, 87000).json()
        assert (again["refund"], again["refund_status"]) == (87000, "Pending")
    assert account(desk)["folio"]["refunds"] == [
        dict(request_id="refund-0001", amount=87000, status="Pending")
    ]
    # A new request cannot refund it a second time.
    assert refund(desk, folio, 87000, "refund-0002").status_code == 409
    assert [p.status for p in rows(db, "Refund")] == ["Pending", "Pending"]

    settle(app.state)  # the existing recovery
    assert refund(desk, folio, 87000).json()["refund_status"] == "Refunded"
    assert [(p.amount, p.status) for p in rows(db, "Refund")] == [
        (80000, "Refunded"),
        (7000, "Refunded"),
    ]
    assert account(desk)["folio"]["balance"] == 0


def test_closed_bill_keeps_its_tax(browser, db, clock, folio, monkeypatch):
    move(clock, 3, 11)
    c = browser("desk")
    pay(c, folio, "10")
    stay = c.get("/api/front-desk/today").json()["stays"][-1]["id"]
    url = f"/api/front-desk/stays/{stay}"
    body = {"expected_total": 80000, "expected_balance": 2800}
    assert c.post(url + "/check-out", json=body).status_code == 200
    monkeypatch.setattr(billing, "TAX", Decimal(20))
    # Every view and limit still uses 92.800, not 96.000.
    bill = account(c)["folio"]
    assert (bill["tax_percent"], bill["tax"], bill["total"]) == ("16", 12800, 92800)
    assert c.get(url).json()["folio"]["balance"] == 2800
    listed = {x["reference"]: x["balance"] for x in c.get(URL).json()["accounts"]}
    # The other bill is still open, so it follows the new rate.
    assert listed == {"DEMO-TODAY": 2800, "DEMO-DEPARTING": 16000}
    assert pay(c, folio, "2.801", attempt="attempt-0002").status_code == 409
    done = pay(c, folio, "2.8", attempt="attempt-0003").json()
    assert done["folio"]["balance"] == 0
    final = invoice(c, folio).json()
    assert (final["tax_percent"], final["total"], final["balance"]) == ("16", 92800, 0)
    # A lower rate later gives nothing back either.
    monkeypatch.setattr(billing, "TAX", Decimal(0))
    assert refund(c, folio, 12800).status_code == 409
    assert refund(c, folio).json()["refund"] == 0


def test_checkout_closes_the_folio(browser, desk, db, clock, folio):
    move(clock, 3, 15)
    c = browser("desk")
    stay = c.get("/api/front-desk/today").json()["stays"][-1]["id"]
    seen = c.get(f"/api/front-desk/stays/{stay}").json()["checkout"]
    # 80.000 + late fee 20.000 = 100.000, tax 16.000, paid 80.000
    assert (seen["total"], seen["balance"]) == (100000, 36000)
    url = f"/api/front-desk/stays/{stay}/check-out"
    body = {"expected_total": 100000, "expected_balance": 36000}
    # A payment after the preview changes the balance, so checkout must be reviewed.
    pay(c, folio, "1")
    r = c.post(url, json=body)
    assert r.status_code == 409 and "payments" in r.json()["detail"]
    r = c.post(url, json=body | {"expected_balance": 35000})
    assert r.status_code == 200 and r.json()["folio"]["balance"] == 35000
    assert charge(c, folio).status_code == 409
    # The balance can still be paid, and the final invoice can still be issued.
    assert pay(c, folio, "35", attempt="attempt-0002").json()["folio"]["balance"] == 0
    final = invoice(c, folio).json()
    assert (final["total"], final["balance"]) == (116000, 0)


def test_dashboard_lines(desk, db, folio):
    charge(desk, folio)
    charge(desk, folio, "1.5", 1, "Credit", "charge-0002")
    db.expire_all()
    first = earned_lines(db, date(2030, 6, 1), date(2030, 6, 2))
    # DEMO-DEPARTING has its last night on 31 May, so it is not included.
    assert sorted(first) == [("Accommodation", 40000), ("Credit", 1500), ("Extra", 5000)]
    assert earned_lines(db, date(2030, 6, 2), date(2030, 6, 3)) == [
        ("Accommodation", 40000)
    ]


def test_overview_and_unknown_records(desk, folio):
    found = desk.get(URL).json()["accounts"]
    assert [(x["reference"], x["balance"]) for x in found] == [
        ("DEMO-TODAY", 12800),
        ("DEMO-DEPARTING", 12800),
    ]
    waiting = account(desk, "demo-suite")
    assert waiting["folio"] is None and waiting["paid"] == 89000
    assert desk.get(f"{URL}/bookings/NOPE").status_code == 404
    assert desk.get(f"{URL}/invoices/99").status_code == 404
    assert charge(desk, 99).status_code == 404
    url = f"{URL}/payments/999/resolve"
    assert desk.post(url, json={"settled": True}).status_code == 404
