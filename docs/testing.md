# Phase 2 · Test results

**Environment.** Linux, Python 3.12.16, FastAPI 0.141.1, SQLAlchemy 2.1.10, SQLite, pytest 9.2.0, Node 24 and Vite 6.4.6. Each checkpoint used separate temporary storage, explicit demo initialization, npm ci and npm run build. The tests inject the clock through make_app and use FastAPI TestClient. Synthetic records only. The HTTPX adapter emitted one Starlette deprecation warning per suite. No assertion was skipped.

| Candidate | New tests included in this step | Cumulative result |
|---|---|---|
| v0.1.0 | 6 | 6 passed in 1.26 s, one adapter warning. Vite production build passed. |
| v0.7.0 | 40 | 71 passed, one adapter warning. Vite production build passed. |
| v0.8.0 | 36 | 107 passed, one adapter warning. Vite production build passed. |

## Commands and observations

Run `python -m pytest -p no:cacheprovider -v --tb=short` at the root. For individual tests, append the indicated path and optionally `::test_name`. Each Pass means that the listed observations matched the executed assertions. Parameterized tests share one description.

### v0.1.0 · Staff access and application setup

FR-AU-01–03 · NFR-03, 06 · `python -m pytest -q tests/test_auth.py`

| Test | Classification | Expected and observed | Result |
|---|---|---|---|
| `test_auth` | API / data integration | Each active role gets the matching subclass. Verify hashed tokens and revocation. | Pass |
| `test_forgery_and_expiry` | API / data integration | Reject incorrect CSRF, cross-site writes and expired sessions. | Pass |
| `test_inactive_and_throttle` | API / data integration | Deny inactive users and throttle the sixth failed attempt. Restore after the window. | Pass |
| `test_cookies_and_sanitized_validation` | API / data integration | Check HttpOnly, SameSite and redacted validation errors. | Pass |
### Student verification — v0.1.0

- Reviewer: Anas Alseddah
- Environment: Windows, Python 3.12.10, Node.js 26.15.1
- Automated tests: 6 passed, 1 warning in 1.63s
- Vite production build: Passed in 2.02s
- Database initialization: Passed
- Manual browser tests: Passed
- Staff login, logout and role identification: Passed
- Invalid credentials rejection: Passed
- Peer review: Pending
### Student verification — v0.2.0

- Owner: Anas Alseddah
- Environment: Windows, Python 3.12.10, Node.js 26.15.1
- Automated tests: 8 passed, 1 warning in 2.65s
- Vite production build: Passed in 3.16s
- Database initialization: Passed
- Room type and rate management: Passed
- Physical room creation and deactivation: Passed
- Duplicate room number rejection: Passed
- Receptionist and housekeeping read-only access: Passed
- Peer review: Pending

### Student verification — v0.3.0

- Owner: Anas Alseddah
- Environment: Windows, Python 3.12.10, Node.js 26.15.1
- Automated tests: 10 passed, 1 warning in 3.38s
- Vite production build: Passed in 2.21s
- Database initialization: Passed
- Public availability search: Passed
- Room type and guest count filtering: Passed
- Date validation: Passed
- Available room quantities and pricing: Passed
- Staff authentication and room management regression: Passed

#### Availability performance benchmark

Command: `python -m tests.measure`

| Metric | Result |
|---|---:|
| Measured requests | 100 |
| Median response time | 84.00 ms |
| 95th percentile | 104.46 ms |
| Maximum response time | 111.62 ms |

All measured search requests completed within the
two-second target under the synthetic benchmark conditions.

Peer review and booking integration remain pending.

### Student verification — v0.4.0

- Owner: Yousef Taha
- Environment: Windows, Python 3.12.10, Node.js 26.15.1
- Guest records tests: 2 passed in 1.18s
- Full automated suite: 12 passed, 1 warning in 4.43s
- Vite production build: Passed in 1.81s
- Database initialization: Passed
- Guest creation and search: Passed
- Guest contact updates: Passed
- Access control and verified linking: Passed in automated tests
- Stay history: Verified using synthetic test records
- Peer review: Pending


### Student verification — v0.5.0

- Owner: Yousef Taha
- Environment: Windows, Python 3.12.10, Node.js 26.15.1
- Booking tests: 7 passed, 1 warning in 4.59s
- Full automated suite: 19 passed, 1 warning in 11.64s
- Final Vite production build: Passed in 2.32s
- Database initialization: Passed
- Manual browser verification: Room search, guest details,
  five-minute hold and successful simulated booking confirmation.
- Booking reference and secret code issuance: Passed
- Automated verification: Fixed hold expiry, payment retries,
  hold release, concurrent booking attempts, duplicate payments,
  transaction recovery and secret hashing.
- UI refinement: Added read-only demonstration card details
  and renamed the hold button to Go to payment.
- Peer review: Pending

### Student verification — v0.6.0

- Owner: Yousef Taha
- Environment: Windows, Python 3.12.10, Node.js 26.15.1
- Booking management tests: 11 passed in 6.83s
- Integration test: 1 passed in 0.54s
- Full automated suite: 31 passed, 1 warning in 11.71s
- Manual browser verification: Booking lookup, date modification,
  additional simulated payment, cancellation and full refund passed.
- Peer review: Pending

#### Performance benchmark

Command: `python -m tests.measure`

| Operation | Requests | Median | P95 | Maximum |
|---|---:|---:|---:|---:|
| Availability search | 100 | 71.10 ms | 92.93 ms | 100.42 ms |
| Booking lookup | 100 | 158.10 ms | 181.27 ms | 186.03 ms |

Both operations met the two-second target under the
local synthetic benchmark conditions.

### v0.7.0 · Arrival and departure

FR-CI-01–04 · NFR-01, 04 · `python -m pytest -q tests/test_front_desk.py tests/integration/test_front_desk_flow.py`

Agent run on 30 December 2026, after merging `main` with v0.1.0–v0.6.0: Windows, Python 3.12, Node 22.20.0. Money is in fils (80000 = 80.000 JOD).

| Test | Classification | Expected and observed | Result |
|---|---|---|---|
| `test_only_reception` | API / security | Guests get 401. Managers and housekeeping get 403 on every front desk action. | Pass |
| `test_check_in_records_everything` | API / data integration | Save the verifier, time, room, statuses, audit record and two nights at 40000 = 80000. | Pass |
| `test_identity_is_required` | API / data integration | Reject a missing ID result. Refuse and audit a mismatch. The booking stays Confirmed. | Pass |
| `test_unsuitable_rooms`, `test_inactive_and_dirty_rooms` | API / data integration | Reject wrong type, Clean, Dirty, OutOfOrder, occupied and inactive rooms. | Pass |
| `test_arrival_window` | API / boundary | 13:59 fails and 14:00 passes. Next day 11:59 passes and 12:00 fails. | Pass |
| `test_no_show_and_repeat_arrival` | API / data integration | Reject a NoShow booking and a second check-in. | Pass |
| `test_one_winner_for_a_room` | Concurrency | Two simultaneous requests for one room give one 200 and one 409. | Pass |
| `test_database_blocks_double_assignment` | Database | A unique index refuses a second active stay in the room. | Pass |
| `test_checkout_updates_everything` | API / data integration | Close the folio, set both CheckedOut states, mark the room Dirty and write history and audit. A repeat fails. | Pass |
| `test_failed_checkout_changes_nothing`, `test_failed_check_in_changes_nothing` | Transaction | An injected failure returns 503 and leaves every record as it was. | Pass |
| `test_departure_policy` | API / boundary | 12:00 and 14:00 add nothing. 14:01 gives 100000. The next day gives 120000, or 140000 after 14:00. | Pass |
| `test_one_stay_for_a_booking` | Concurrency | Two rooms requested at once for one booking give one stay and one folio. | Pass |
| `test_changed_booking_needs_a_new_id_check` | API / security | Relinking the booking to another guest makes the open screen stale. Refuse until the ID is checked again. | Pass |
| `test_overdue_guest_keeps_the_room`, `test_overdue_guest_blocks_a_new_hold` | Integration | At 11:59 the last suite can be sold for tonight. From 12:00 until checkout it cannot, also after midnight. | Pass |
| `test_zero_late_fee`, `test_wrong_settings_are_refused` | Configuration | Explain a zero fee correctly. Reject negative, too large, empty and non-numeric values. | Pass |
| `test_missing_folio_is_reported` | API / recovery | Give a clear 409 and change nothing. | Pass |
| `test_booked_guest_arrives_and_leaves` | End to end | Search, hold, payment, check-in and checkout. Guest history shows the real stay. | Pass |
| `test_early_departure_needs_confirmation` | API | Reject without confirmation. With it, all booked nights stay charged. | Pass |
| `test_new_charge_must_be_reviewed` | API | Reject checkout if the charges changed after they were shown. | Pass |
| `test_today_and_unknown_records` | API | List current arrivals and stays. Unknown records give 404. | Pass |

**First run:** 32 passed and 2 failed, because the test moved past the eight-hour staff session. The tests now sign in again.

**Review fixes:** a private team review found that check-in accepted a booking that had been relinked to another guest, and that an occupied room could be sold again after the booked departure. Both were reproduced, corrected and tested.

**Agent browser check (headless Chrome, synthetic data):** find a paid booking, refuse a mismatched ID, relink the booking and see the stale screen refused, check in, see an overdue stay and check it out with charges. All steps showed the expected text with no page errors.

**Pending:** Mohammad's own browser check, Zein's review, and Anas's review of the overdue rule in `inventory.py`.

### v0.8.0 · Billing and simulated payments

FR-BL-01–05 · NFR-03, 04 · `python -m pytest -q tests/test_billing.py tests/integration/test_billing_flow.py`

Agent run on 31 December 2026: Windows, Python 3.12, Node 22.20.0, with v0.1.0–v0.7.0. Tax is 16%.

| Test | Classification | Expected and observed | Result |
|---|---|---|---|
| `test_only_reception` | API / security | Guests get 401. Managers and housekeeping get 403 on every billing action. | Pass |
| `test_worked_example` | Arithmetic | Match `billing_rules.md` Section 10: 172.500 + 27.600 = 200.100, paid 150.000, due 50.100. | Pass |
| `test_booking_payment_is_counted_once` | API / data integration | Two nights at 40.000 give 80.000. The booking payment lowers the balance once. | Pass |
| `test_rounding_half_up` | Arithmetic / boundary | 0.5, 1.5 and 2.5 fils round up. 0.45 rounds down. A zero tax rate gives 0. | Pass |
| `test_charge_is_added_once`, `test_invalid_charges` | API / validation | A repeated request adds one line. Reject zero, negative, over-precise and non-numeric values. | Pass |
| `test_credit_lowers_the_bill` | API | A 10.000 credit gives 81.200. Reject a credit above the charges. | Pass |
| `test_issued_invoice_never_changes` | API / data integration | A later charge and a new tax rate leave the first invoice unchanged. The second has a new number. A later payment changes only the balance now. | Pass |
| `test_additional_payment`, `test_declined_payment_is_kept` | API / data integration | Reject zero and more than the balance. A repeated attempt pays once. A decline is kept and changes nothing. | Pass |
| `test_simultaneous_payments` | Concurrency | Two payments of the full balance at once give one 200 and one 409. | Pass |
| `test_failed_commit_is_reversed` | Transaction | A failed save leaves a linked reversal and the same balance. A retry reports `Reversed`. | Pass |
| `test_uncertain_payment` | API / reconciliation | Block other payments and refunds until the result is recorded. No second attempt is created. | Pass |
| `test_late_booking_payment_goes_back` | API / reconciliation | A payment confirmed after the hold ended is reversed. The booking stays Expired. | Pass |
| `test_refund_only_returns_the_extra` | API / data integration | Refund 87.000 over two linked debits, once. With nothing extra, record the decision only. | Pass |
| `test_repeated_zero_refund_stays_zero` | API / repeated request | A request that returned 0 still returns 0 after a later credit. A new request refunds 23.200 once. | Pass |
| `test_refund_request_cannot_be_reused` | API / repeated request | The same request ID with another reason or amount gives 409. One refund exists. | Pass |
| `test_refund_must_match_what_was_shown` | API / concurrency | A colleague's credit changes 11.600 to 23.200. The old amount is refused and nothing is refunded until the new amount is confirmed. | Pass |
| `test_simultaneous_refunds` | Concurrency | The same request sent twice at once refunds 11.600 once. | Pass |
| `test_failed_settlement_is_not_reported_as_refunded` | API / recovery | Settlement fails after the refund is saved. Every retry reports `Pending` and adds nothing. After recovery the same request reports `Refunded`, with one refund for each of the two debits. | Pass |
| `test_closed_bill_keeps_its_tax` | API / data integration | Change the tax from 16% to 20% after check-out. The closed bill stays 92.800 in every view and limit. An open bill uses 20%. | Pass |
| `test_checkout_closes_the_folio` | API / data integration | Add the late fee and show 36.000 due. Refuse checkout if a payment changed the balance after the preview. A closed folio refuses charges but accepts payment. | Pass |
| `test_longer_stay` | End to end | Two nights extended to three, plus 2.500: total 185.600, paid 157.500, collect only 28.100. | Pass |
| `test_shorter_again_then_cancelled` | End to end | Refund 52.500, then 105.000. The total returned is never more than the 157.500 paid. | Pass |
| `test_uncertain_date_change_goes_back` | Reconciliation | A payment found after an unfinished date change is reversed. The dates stay the same. | Pass |
| `test_dashboard_lines` | Integration | Return only the lines dated inside the period. | Pass |
| `test_overview_and_unknown_records` | API | List balances. Unknown records give 404. | Pass |

**With the other branches:** v0.9.0 and v0.10.0 were added in a separate copy. All housekeeping and front desk tests passed. The dashboard showed 80.000 JOD from the demo folio. Two dashboard tests failed because they expect billing to be absent: `test_revenue_waits_for_billing` and `test_revenue_from_folio_lines`. They need an update in v0.10.0.

**Agent browser check (headless Chrome, synthetic data):** add an extra, record a declined, an uncertain and an approved payment, issue an invoice, add a credit, refund 5.800 JOD and check out. All steps showed the expected text with no page errors.

**Second browser check (31 December 2026):** lose the answer to a saved payment, retry a credit that never arrived, change a refund amount before confirming it, and settle a refund under "Needs review". The payment and the credit were each recorded once. The changed refund needed a new confirmation. No page errors.

**Third browser check (31 December 2026):** make settlement fail on a test server. The screen shows "Refund pending" and no refund button. After the maintenance command it shows the refund as completed and the bill as settled. No page errors.

**Pending:** Mohammad's own browser check and Zein's review.

### v0.9.0 · Housekeeping and room readiness

FR-OP-01–03 · NFR-04 · `python -m pytest -q tests/test_housekeeping.py tests/integration/test_housekeeping_flow.py`

Environment: Linux, Python 3.13.18, Node 22.24.0. Full suite with v0.1.0–v0.8.0: 120 passed, one adapter warning. Vite production build passed. Before integration, the branch alone passed 25 tests.

| Test | Classification | Expected and observed | Result |
|---|---|---|---|
| `test_only_housekeeping_changes_rooms` | API / data integration | 401 without a session, 403 for receptionist and manager. No change and no history row. | Pass |
| `test_cleaning_transitions` | API / data integration | All nine from/to pairs. Three are accepted with a history row and audit event. Six return 400 and change nothing. | Pass |
| `test_block_and_return` | API / data integration | A reason is required and a past end date is refused. The room is Clean and OutOfOrder together. Returning it sets Dirty. | Pass |
| `test_block_never_expires_by_itself` | API with controlled clock | The room stays blocked after its expected end date. | Pass |
| `test_occupied_inactive_and_unknown_rooms` | API / data integration | Occupied and inactive rooms are refused and unchanged. An unknown room returns 404. | Pass |
| `test_assignment_rule` | Data integration | Wrong type, inactive, blocked, unready and occupied rooms are refused. An inspected free room is accepted. | Pass |
| `test_checkout_marks_room_dirty` | Data integration | The room becomes Dirty with a SYSTEM history row. A rollback leaves both unchanged. | Pass |
| `test_shortage_warning_stays_until_resolved` | API / data integration | Blocking a booked room keeps the booking and shows a shortage on every later read, until the room returns. | Pass |
| `test_history_view` | API / data integration | Newest first, with actor and old and new values. | Pass |
| `test_room_through_a_whole_stay` | System, through the API | A paid booking is refused an uninspected room, checked in after inspection, protected while occupied, and checked out. One SYSTEM history row and one receptionist audit event are written. A refused check-out writes neither. | Pass |
| `test_blocked_room_with_a_paid_booking` | System, through the API | The booking stays Confirmed, a new hold is refused and the room returns as Dirty. | Pass |

**Room transitions compared with the API**

| From | To Dirty | To Clean | To Inspected |
|---|---|---|---|
| Dirty | 400 | 200 | 400 |
| Clean | 200 | 400 | 200 |
| Inspected | 400 | 400 | 400 |

**Browser check by the agent (Chromium).** The Housekeeping link appears for housekeeping only. Inspection, return to cleaning, block, past-date refusal, history and return to service worked. No page errors, and no sideways scrolling at 390 px.

**Peer review.** A teammate's review on 31 December 2026 found two copies of the room rule and a warning that disappeared after a refresh. Both were corrected. Two simultaneous check-ins for one room are covered by the v0.7.0 tests.

### Student verification — v0.9.0

- Owner: Zein A. Sunoqrot
- macOS, Python 3.11, branch before integration: 25 passed, build passed
- Browser: The agent demonstrated the screen on this local copy. The student's own check is pending
- Integrated version: Pending
- Peer review: Findings corrected, approval pending

### v0.10.0 · Operations dashboard

FR-OP-04 · NFR-03 · `python -m pytest -q tests/test_dashboard.py tests/integration/test_dashboard_flow.py`

Environment: Linux, Python 3.13.18, Node 22.24.0. Full suite with v0.1.0–v0.9.0: 143 passed, one adapter warning. Vite production build passed. Before integration, the branch alone passed 41 tests.

| Test | Classification | Expected and observed | Result |
|---|---|---|---|
| `test_manager_only` | API | 401 without a session, 403 for receptionist and housekeeping, before the dates are read. | Pass |
| `test_invalid_periods` | API | Eight invalid periods return 400: equal, reversed, unreadable, impossible, another date format, longer than 366 nights, and the last possible date with and without an end. | Pass |
| `test_default_is_the_hotel_day` | API with controlled clock | The default is one night from today in Amman, also just after midnight. | Pass |
| `test_agreed_occupancy_example` | API / data integration | Two usable rooms over two nights with one occupied give 2 / 4 = 50%. | Pass |
| `test_history_decides_past_capacity` | API / data integration | Past capacity follows blocks and deactivation: 6, 5, 4 and 5 rooms. | Pass |
| `test_no_capacity_is_unavailable` | API / data integration | No usable rooms, no records or future nights give no rate. | Pass |
| `test_stays_crossing_the_period` | API / data integration | Early departure, overdue guest and current stay are counted on the correct nights, once per room. | Pass |
| `test_arrivals_and_departures` | API with controlled clock | Only expected guests in the period are counted. A lapsed booking leaves at noon the next day. | Pass |
| `test_readiness_counts_each_active_room_once` | API / data integration | Five counts add up to the active rooms and ignore the period. | Pass |
| `test_revenue_without_charges` | API / data integration | No folio lines give 0.000. A future period has no revenue figure. | Pass |
| `test_revenue_from_folio_lines` | API with substituted folio lines | Two nights at 40.000 and two extras at 2.500 give 85.000. Credits reduce it and future lines wait. | Pass |
| `test_dashboard_changes_nothing` | API / data integration | No audit or history rows are added. | Pass |
| `test_late_arrival_does_not_change_the_past` | System, through the API | A guest booked for 10 June who checks in on 11 June does not occupy 10 June. The booked night is still charged. | Pass |
| `test_revenue_follows_the_folio` | System, through the API | A paid booking earns 0.000 before check-in, 89.000 for the first night, 92.500 after two extras and a credit, and 181.500 with the second night. Another payment changes nothing. | Pass |
| `test_early_and_overdue_departures` | System, through the API | A guest still in the room after 12:00 on the departure date occupies tonight and is counted as overdue, also on the next day. After check-out the night is free and the room is Dirty. | Pass |
| `test_manager_and_front_desk_see_a_shortage` | System, through the API | Blocking a booked room shows the shortage on the dashboard and the front desk until the room returns. The manager can read the reason in the room history and is refused a change. | Pass |

**Independent tally of a sample week.** Records written directly to a temporary database, 24 to 31 December 2026, six usable rooms.

| Room | Stay | Nights in the period |
|---|---|---:|
| 101 | 25–28 December, checked out | 3 |
| 102 | 27–31 December, in the hotel | 4 |
| 103 | 29–30 December, due today | 1 |
| Total | | 8 of 42 = 19.0% |

The dashboard showed 8 of 42 and 19%, with two expected arrivals and one expected departure, matching the records.

**Browser check by the agent (Chromium).** The Dashboard link appears for the manager only. Today, last seven nights, a chosen period and the invalid-period message worked. On the integrated version every navigation page opened for the receptionist, housekeeping and manager. No page errors, and no sideways scrolling at 390 px.

**Peer review.** A teammate's review on 31 December 2026 found that a late arrival changed past occupancy, that two revenue tests failed with real billing, and that the date 9999-12-31 returned 503. All three were corrected. The late-arrival test fails on the old code and passes on the new code. The optional improvements were added too: the shortage warning on the front desk, room history for the manager and overdue departures. The agent opened all three in Chromium with no page errors and no sideways scrolling at 390 px.

### Student verification — v0.10.0

- Owner: Zein A. Sunoqrot
- macOS, Python 3.11, branch before integration: 41 passed, build passed
- Browser: The agent demonstrated the screen on this local copy. The student's own check is pending
- Integrated version: Pending
- Peer review: Findings corrected, approval pending
