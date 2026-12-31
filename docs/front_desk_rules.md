# Increment 7 · Front desk rules

**Owner:** Mohammad Ameerah · **Requirements:** FR-CI-01–04, NFR-01, NFR-04
**Design:** [sequence](../uml/seq_checkin_checkout.puml), [activity](../uml/activity_checkin_checkout.puml), [guest ERD](../uml/erd_guest.drawio)
**Code:** `src/backend/front_desk.py`, `src/backend/billing.py`, `src/frontend/src/FrontDesk.jsx`

## Arrival

1. Only a signed-in receptionist can use these actions. The API checks this on every request.
2. The booking must be `Confirmed`. Check-in is open from 14:00 on the arrival date until just before 12:00 the next day (hotel time).
3. The receptionist compares the ID with the booked guest and records the result. A mismatch is refused and audited. No ID number or image is stored. If the booking changed after it was opened, the answer is refused and the ID must be compared again.
4. The room must be the reserved type, active, in service, free and `Inspected`.
5. The stay, reservation status, folio, night charges and audit record are saved together or not at all.

`room_problem()` in `front_desk.py` holds the room rule, so Increment 9 can reuse it.

## Departure

| Case | Result |
|---|---|
| Before the departure date | Allowed after the receptionist confirms it. All booked nights stay charged. |
| Departure date, up to 14:00 | No extra charge (standard time 12:00 plus 120 minutes). |
| After 14:00 | One late fee of 50% of the booked night. |
| On a later date | One extra night per date, then the same late-fee rule for that day. |
| Stay already checked out | Refused. |

**Overdue guest.** From 12:00 on the departure date until checkout, a guest who is still checked in keeps the room for tonight. Search, new bookings, date changes and room changes all use this rule (`occupied_until()` in `inventory.py`). The front desk list shows the stay as `OVERDUE`. If a confirmed guest is due the same night, the receptionist has to resolve it. No booking is cancelled automatically.

The receptionist sees the charges first. If they change before the request arrives, checkout is refused so they can be reviewed.

Checkout closes the folio, sets the stay and reservation to `CheckedOut`, marks the room `Dirty` and writes room history and audit records together.

## Decisions to approve

| Decision | Used for now | With |
|---|---|---|
| Room readiness | `Inspected` only, as in `design_v0.9.0_housekeeping.md` | Zein |
| Arrival before 14:00 | Refused | Yousef |
| Late departure | 120 minutes free, then 50%. Set by `HOTEL_LATE_GRACE_MINUTES` (0–720) and `HOTEL_LATE_FEE_PERCENT` (0–100) | All |
| Early departure | No credit for unused nights | Yousef, Zein |
| Overdue guest | Counts as occupying tonight from 12:00 until checkout | Anas, Yousef |
| Changing a booking to `NoShow` | Done by Increment 6. Increment 7 only refuses arrivals after the deadline | Yousef |

## Limits of this version

- `python -m src.backend.demo` adds synthetic bookings, only when the database has none.
- Tax, payments, extras and invoices are in v0.8.0. See [billing_rules.md](billing_rules.md).
