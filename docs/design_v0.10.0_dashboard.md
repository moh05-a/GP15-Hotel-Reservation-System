# Increment 10 Design — Operations Dashboard (`v0.10.0-design`)

**Owner:** Zein A. Sunoqrot  
**Requirements:** `FR-OP-04`, `NFR-03`  
**Diagrams:** [seq_dashboard.puml](../uml/seq_dashboard.puml) ([rendered](../uml/rendered/seq_dashboard.svg)), [use_case_operations.puml](../uml/use_case_operations.puml) ([rendered](../uml/rendered/use_case_operations.svg))  
**Status:** Implemented in v0.10.0 with real stays and billing. The team still has to approve the formulas. Section 7 lists what is still open.

## 1. Access and date filter

- **Role:** Hotel Manager only, checked by the backend before any hotel data is read. Requests use the staff session cookie from Increment 1.
- **Period:** `[start_date, end_date)`. The start date is included and the end date is excluded, the same convention as reservations.
- **Default:** today to tomorrow, which is one hotel night. "Today" is the hotel-local date, not the server's.
- **Validation:** `end_date <= start_date` is rejected with `400 Bad Request`.

## 2. Metrics, sources and periods

| Metric | Definition | Source | Period |
|---|---|---|---|
| **Occupancy rate** | occupied room-nights ÷ eligible room-nights × 100 | `Stay`, `Room`, `RoomStatusHistory` | Selected period |
| **Expected arrivals** | `Confirmed` reservations with `check_in_date` in the period | `Reservation` | Selected period |
| **Expected departures** | `CheckedIn` stays whose reservation has `check_out_date` in the period | `Stay`, `Reservation` | Selected period |
| **Earned revenue** | Accommodation + extras − credits, from folio lines dated in the period | `FolioCharge`, `Folio`, `Stay` | Selected period |
| **Room readiness** | Number of active rooms in each current condition | `Room`, `Stay` | **Now**, not affected by the date filter |
| **Overdue departures** | Guests still checked in after 12:00 on their departure date, whatever that date was | `Reservation` | **Now**, not affected by the date filter |

### Occupancy

- A room-night is **occupied** when an actual stay covers that night. The arrival night counts and the departure date does not.
- A room-night is **eligible** when the room was active and `InService` on that date. Past dates use `RoomStatusHistory`, because `Room` holds only the current condition.
- **v0.10.0 rules (proposed):** a room's condition at the end of the day decides whether that night is eligible. An occupied night is always eligible. Nights after tonight are not measured. A stay starts at its recorded check-in date, so a late arrival does not fill the nights before it, even though billing charges them. An active stay counts up to its planned departure. A guest who is still in the room after 12:00 on that date keeps it for tonight, the same rule as availability.
- If there are no eligible room-nights, show the rate as unavailable (proposed) instead of 0%.

### Expected arrivals and departures

These count what is **still expected**. A reservation leaves the arrivals count once the guest checks in, and a stay leaves the departures count once the guest checks out. They are not historical totals. Expected departures covers planned dates in the period only, so a guest who was due on an earlier day appears in **overdue departures** instead.

## 3. Earned revenue and advance payments

Money received and money earned are different things.

| | Advance booking payment | Earned revenue |
|---|---|---|
| Recorded in | `PaymentTransaction` | `FolioCharge` |
| When | Before the booking is confirmed | On the `service_date` of each night or extra |
| On the dashboard | **Not counted** | Counted |

- Accommodation is stored as one line per night with its own `service_date` ([billing rules](billing_rules.md)), so a stay that crosses the period counts only the nights inside it.
- All nights are posted at check-in, including nights that have not happened yet. **Proposed:** never count a line dated after today.
- `Credit` lines reduce revenue. Payments, refunds and reversals are not revenue lines.
- **Proposed:** show revenue before tax. The figure covers folio charges only, including booked nights kept after an early departure and late check-out charges.

## 4. Room readiness

Increment 9 stores cleaning and operational status separately and derives occupancy from an active stay. **Proposed:** the dashboard shows each active room once, using the first match:

1. `OutOfOrder`
2. `Occupied`, when the room has an active stay
3. Its cleaning status: `Inspected`, `Clean` or `Dirty`

This is a display rule only. It does not add `Occupied` to the room fields. The five counts add up to the number of active rooms.

## 5. API

`GET /api/dashboard/metrics?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`

| Response | When |
|---|---|
| `200 OK` | Returns `occupancy_rate`, `expected_arrivals`, `expected_departures`, `recognized_revenue` and `room_readiness` (`inspected`, `clean`, `dirty`, `occupied`, `out_of_order`) |
| `400 Bad Request` | Invalid date or `end_date <= start_date` |
| `401 Unauthorized` | No session, or it is expired or revoked |
| `403 Forbidden` | Signed in, but not a Hotel Manager |

`recognized_revenue` is the earned revenue defined in Section 3. The field name is unchanged from the first version. The response also returns the period and the two room-night counts behind the rate. A period is limited to 366 nights.

**Connection to billing.** The dashboard uses `earned_lines(db, start, end)` from `billing.py`, which returns `(kind, amount)` for each folio line dated in `[start, end)`, with positive amounts in fils. `recognized_revenue` is `null` only for a period that has not started. `room_shortages` lists room types whose bookings need more rooms than are usable. `overdue_departures` is the current number of overdue guests.

**Room history.** The manager can choose a room on the dashboard and read its history. It uses `GET /api/housekeeping/{room}/history` from Increment 9 and is read-only.

## 6. UC-OP-02 — View operations dashboard

| Field | Description |
|---|---|
| **Actor** | Hotel Manager |
| **Trigger** | The manager opens the dashboard or changes the dates |
| **Precondition** | Manager is signed in with an active session |
| **Main flow** | 1. Manager selects a period or keeps the default. 2. Backend checks the session and role. 3. It validates the dates. 4. It calculates the period metrics from stored records. 5. It counts the current room conditions. 6. Manager sees the results with the period shown. |
| **Alternatives** | No valid session: `401`. Another role: `403`. Invalid period: `400`. No hotel data is returned in these cases. |
| **Postcondition** | Nothing is changed. The dashboard is read-only. |

**Worked example.** Two eligible rooms over two nights give 4 eligible room-nights. One room is occupied on both nights and the other is empty, so occupancy is 2 ÷ 4 = **50%**. The stay costs 40.000 JOD per night with two extras at 2.500, so earned revenue for the period is **85.000 JOD** before tax. A deposit paid now for a future stay leaves the 85.000 unchanged.

## 7. Open decisions

| Topic | Decision needed | With |
|---|---|---|
| Occupancy denominator | Confirm the v0.10.0 rules in Section 2, including a room blocked for only part of a day | Mohammad |
| Zero eligible rooms | Confirm showing "unavailable" | Mohammad |
| Revenue | Confirm the pre-tax figure and the rule about future-dated lines | Mohammad |
| Non-refunded bookings | Whether a payment kept after a late cancellation or `NoShow` counts as revenue. It has no stay or folio, so this design does not count it | Yousef, Mohammad |
| Readiness order | Confirm the display order in Section 4 | Mohammad |
| Error codes | v0.10.0 returns `400` for an unreadable date. Other modules use `422` | Anas |

The implementation is in `src/backend/dashboard.py` and `src/frontend/src/Dashboard.jsx`. Results are in [testing.md](testing.md).
