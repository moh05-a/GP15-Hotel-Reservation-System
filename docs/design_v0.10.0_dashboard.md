# Increment 10 Design — Operations Dashboard (`v0.10.0-design`)

**Owner:** Zein A. Sunoqrot  
**Requirements:** `FR-OP-04`, `NFR-03`  
**Diagrams:** [seq_dashboard.puml](../uml/seq_dashboard.puml) ([rendered](../uml/rendered/seq_dashboard.svg)), [use_case_operations.puml](../uml/use_case_operations.puml) ([rendered](../uml/rendered/use_case_operations.svg))  
**Status:** Phase 1 correction, pending review by Mohammad (Increments 7–8). Formulas are proposals until the team agrees. Section 7 lists what is still open.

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

### Occupancy

- A room-night is **occupied** when an actual stay covers that night. The arrival night counts and the departure date does not.
- A room-night is **eligible** when the room was active and `InService` on that date. Past dates use `RoomStatusHistory`, because `Room` holds only the current condition.
- If there are no eligible room-nights, show the rate as unavailable (proposed) instead of 0%.

### Expected arrivals and departures

These count what is **still expected**. A reservation leaves the arrivals count once the guest checks in, and a stay leaves the departures count once the guest checks out. They are not historical totals.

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
- **Proposed:** show revenue before tax.

## 4. Room readiness

Increment 9 stores cleaning and operational status separately and derives occupancy from an active stay. **Proposed:** the dashboard shows each active room once, using the first match:

1. `OutOfOrder`
2. `Occupied`, when the room has an active stay
3. Its cleaning status: `Inspected`, `Clean` or `Dirty`

This is a display rule only. It does not add `Occupied` to the room fields. The five counts add up to the number of active rooms.

## 5. Planned API

`GET /api/dashboard/metrics?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`

| Response | When |
|---|---|
| `200 OK` | Returns `occupancy_rate`, `expected_arrivals`, `expected_departures`, `recognized_revenue` and `room_readiness` (`inspected`, `clean`, `dirty`, `occupied`, `out_of_order`) |
| `400 Bad Request` | Invalid date or `end_date <= start_date` |
| `401 Unauthorized` | No session, or it is expired or revoked |
| `403 Forbidden` | Signed in, but not a Hotel Manager |

`recognized_revenue` is the earned revenue defined in Section 3. The field name is unchanged from the first version.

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
| Occupancy denominator | How to count a room blocked for only part of a day, and same-day changes | Mohammad |
| Zero eligible rooms | Confirm showing "unavailable" | Mohammad |
| Revenue | Confirm the pre-tax figure and the rule about future-dated lines | Mohammad |
| Non-refunded bookings | Whether a payment kept after a late cancellation or `NoShow` counts as revenue. It has no stay or folio, so this design does not count it | Yousef, Mohammad |
| Readiness order | Confirm the display order in Section 4 | Mohammad |
| Error codes | Whether an unreadable date returns `400` or the framework's validation code | Anas |

This document describes a design. Dashboard code and tests belong to `v0.10.0`.
