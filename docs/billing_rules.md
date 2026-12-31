# Increment 8 — Billing and Payments: Rules

**Owner:** Mohammad Ameerah
**Scope:** `v0.8.0-design`
**Requirements:** FR-BL-01–05, FR-CI-03–04, NFR-03, NFR-04
**Design sources:** [class diagram](../uml/class_billing.puml), [billing ERD](../uml/erd_billing.drawio), [billing sequence](../uml/seq_billing.puml), [payment states](../uml/uml/state_payment.puml), [check-in/check-out sequence](../uml/seq_checkin_checkout.puml)
**Status:** Proposed working decisions, pending review by Yousef (Increment 5) and Zein (Increment 10). Section 11 lists the values used in v0.8.0 that still need approval.

## 1. Currency and rounding

- Currency is JOD with 3 decimal places (1 JOD = 1000 fils).
- Money is stored as an exact decimal (`DECIMAL(12,3)`) or integer fils, never as float.
- Proposed rounding: round half up, applied once to the tax on the invoice subtotal. Line totals are exact (quantity × unit price).

## 2. Folio

- Each stay has at most one folio, opened in the same transaction as check-in. `FOLIO.stay_id` is a unique foreign key.
- States: `Open` (charges can be added) → `Closed` (at check-out).
- A closed folio rejects new charges.
- Accommodation charge = nights × `nightly_rate_snapshot` from the reservation, never the current room rate.
- Nights = check-out date − check-in date (check-in inclusive, check-out exclusive).
- Accommodation is stored as one line per night with its own `service_date`, so the dashboard can count only earned nights.

## 3. Folio charges

- Kinds: `Accommodation`, `Extra` and `Credit`. A `Credit` line lowers the charges, for example to correct a mistake on an open folio. It is not a payment.
- Fields: kind, description, quantity (> 0), unit price (≥ 0), service date, posting time and unique `request_id`.
- Only a receptionist can add charges. The audit event records who posted each one.
- A repeated `request_id` returns the existing charge and never creates a duplicate.

## 4. Tax and invoice

- The tax rate is a configuration value (`HOTEL_TAX_PERCENT`). See Section 11.
- An open folio uses the current rate. Check-out saves the rate, tax and total on the folio. A later rate never changes a closed bill, its balance or its refund limit.
- Proposed taxable amount: accommodation + extras − credit lines.
- subtotal = sum of lines; tax = round_half_up(subtotal × rate, 3); total = subtotal + tax.
- An invoice has a unique number and stores a snapshot of its lines, rate, subtotal, tax and total. Later changes never alter it.
- A folio may have more than one invoice. Issuing another invoice does not add charges.
- The invoice view shows the invoice number, booking reference, guest name, lines, subtotal, tax, total, net paid and balance due.
- It never shows card data or the secret booking code.

## 5. Payments (all simulated)

The Backend API simulates payments in process. There is no gateway, bank connection, card number or CVV.

- Kinds: `Booking` (mandatory, before confirmation), `Additional`, `Refund`, `Reversal`.
- Statuses: `Pending`, `Successful`, `Failed`, `Reversed`, `Refunded`, `NeedsReconciliation`.
- Every payment belongs to one reservation (`reservation_id`), so a booking payment can exist before the stay and its folio.
- Every attempt has a unique `attempt_id`. Repeating it returns the original result.
- The amount must be > 0. An additional payment cannot exceed the balance due.
- Failed attempts are kept. The reservation stays `Pending` and its original five-minute deadline does not change. A retry uses a new `attempt_id`.

### Counting a booking payment once

At check-in the folio reads the settled payments through Stay → Reservation. It does not copy them into a folio line or create a second payment.

- **Net paid** = successful `Booking` and `Additional` payments − completed refunds − completed reversals.
- **Balance due** = invoice total − net paid.

## 6. Reversals and reconciliation

A refund or reversal is a **separate transaction** whose `original_id` points to the original payment on the same reservation.

| Transaction | Completed status | Unknown or failed result |
|---|---|---|
| `Booking`, `Additional` | `Successful` | `Failed` if declined, `NeedsReconciliation` if unknown |
| `Refund` | `Refunded` | `NeedsReconciliation` |
| `Reversal` | `Reversed` | `NeedsReconciliation` |

- The original payment stays `Successful`, so the adjustment is subtracted exactly once.
- Create a reversal when a payment succeeded but the hold expired or the confirmation commit failed.
- If the commit result itself is unknown, check it first. Do not reverse a payment for a booking that was confirmed.
- An unresolved adjustment is not counted as paid back and is not repeated blindly. Resolve the same attempt to its verified result and audit the change.

## 7. Refunds

| Case | Refund |
|---|---|
| Confirmed booking cancelled at least 24 hours before 14:00 on the check-in date | 100% of the eligible net booking payment |
| Cancelled less than 24 hours before, but before 14:00 | None |
| At or after 14:00 on the check-in date | Ordinary cancellation is not allowed |
| `NoShow` at noon the next day | None |
| Unpaid `Pending` hold cancelled or expired | Nothing to refund. Reverse a payment that succeeds too late |
| Date change to a cheaper stay | Refund the difference after the change commits |
| Date change to a costlier stay | Collect the difference before the change commits. Reverse it if the change fails |

- Total refunds and reversals can never exceed the original payments, including adjustments still waiting for reconciliation.
- If a refund covers more than one original payment, create one linked refund per original.
- The receptionist confirms the amount shown. If the server calculates another amount, nothing is refunded and the bill must be checked again.
- Every accepted refund request is saved with its reason and amount, also when the amount is 0. The same request always returns its first result. The same `request_id` with another reason or amount is refused.
- A refund is saved as `Pending` first and settled right after. If settlement fails, it stays `Pending` and the bill shows "Refund pending". Repeating the request reports this state and creates nothing new. `python -m src.backend.maintenance` completes pending refunds.
- When no refund is due, record the decision and reason in the audit event. Do not create a payment transaction of 0.
- A failed refund does not undo a committed cancellation.

## 8. Check-out (FR-CI-03, FR-CI-04)

- Standard check-out is 12:00.
- One transaction adds any agreed adjustment, closes the folio, sets the stay and reservation to `CheckedOut`, marks the room `Dirty` and writes the audit event. If any step fails, all are rolled back.
- The system then shows the balance due.
- Early and late fees are open. An agreed fee would be posted as an `Extra` line before the folio closes.

## 9. Security and audit

- Direct billing actions are receptionist-only and checked by the backend. Guest booking, change and cancellation requests can trigger only the payment or refund for that one booking.
- Audit folio opened/closed, charge added, invoice issued, payment, reversal and refund (who, when, record, outcome). No secrets are logged.

## 10. Worked example and design checks

The 16% rate below is provisional, not an agreed rate.

| Step | JOD |
|---|---:|
| 3 nights × 50.000 | 150.000 |
| Extras | 22.500 |
| Subtotal | 172.500 |
| Tax at 16% | 27.600 |
| Invoice total | 200.100 |
| Booking payment already made | 150.000 |
| Balance due | 50.100 |

1. The booking payment lowers the balance once and appears as one transaction.
2. A repeated charge request creates no second line, and a repeated `attempt_id` creates one transaction.
3. A failed payment cannot confirm a booking and does not extend the hold.
4. A payment that succeeds after expiry creates a linked reversal. An unknown reversal is flagged for reconciliation.
5. Cancelling exactly 24 hours before gives a full refund. One minute later gives none.
6. Refunds and reversals can never exceed what was paid.
7. A closed folio rejects charges, and an issued invoice never changes.

The v0.8.0 tests cover these checks, together with the v0.5.0 booking tests. Results are in [testing.md](testing.md).

## 11. How v0.8.0 works for now

These values let the version run. The team still has to approve them.

| Topic | Used in v0.8.0 | Approve with |
|---|---|---|
| Tax rate | 16%, set by `HOTEL_TAX_PERCENT`. It applies to rooms, extras and late fees | All |
| Rounding | Half up, once on the subtotal | All |
| Booking payment | Covers the room price without tax, as in v0.5.0. The tax is due during the stay | Yousef |
| Late and early check-out | See [front_desk_rules.md](front_desk_rules.md) | All |
| Unpaid balance | Check-out is allowed. The balance is shown and can be paid later | Zein |
| Tax rate change | Open stays use the new rate. Closed stays keep the rate saved at check-out | All |
| Refund on a stay | Only the amount paid above the bill. The server calculates it and the receptionist confirms it | Yousef |
| Uncertain payment | The receptionist checks it and records "received" or "not received". Other payments and refunds for that booking wait | Yousef |

## 12. Implementation notes

- **Code:** `src/backend/billing.py`, `src/frontend/src/Billing.jsx`, `tests/test_billing.py`.
- **Reused:** `payments.py` from v0.5.0 records every payment, reversal and refund. Billing does not keep a second payment table.
- **Money:** stored as integer fils. IDs are integers, as in v0.1.0. The class diagram and ERD show the design types (UUID and decimal). Reasons are kept in the audit events.
- **Cancellation and date-change refunds:** `booking_changes.py` (v0.6.0). Billing refunds only money paid above the current bill.
- **For v0.10.0:** `earned_lines(db, start, end)` returns the folio lines for the revenue figure.
- **Late success:** if an uncertain payment is confirmed but its booking or date change was never made, billing reverses it.
- **Invoice:** lines, rate, totals, paid and balance due are a snapshot. If payments follow, the screen also shows the balance now.
- **Check-out:** refused if the charges or payments changed after the receptionist saw them.
- **Database:** billing adds the tables `folio`, `folio_charge`, `invoice` and `refund_request`. Start the demo with a new database file. A file made by an earlier v0.8.0 build has no saved tax columns and will not work.
