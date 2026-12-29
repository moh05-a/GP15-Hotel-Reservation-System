# Phase 2 · Test results

**Environment.** Linux, Python 3.12.16, FastAPI 0.141.1, SQLAlchemy 2.1.10, SQLite, pytest 9.2.0, Node 24 and Vite 6.4.6. Each checkpoint used separate temporary storage, explicit demo initialization, npm ci and npm run build. The tests inject the clock through make_app and use FastAPI TestClient. Synthetic records only. The HTTPX adapter emitted one Starlette deprecation warning per suite. No assertion was skipped.

| Candidate | New tests included in this step | Cumulative result |
|---|---|---|
| v0.1.0 | 6 | 6 passed in 1.26 s, one adapter warning. Vite production build passed. |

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

### v0.9.0 · Housekeeping and room readiness

FR-OP-01–03 · NFR-04 · `python -m pytest -q tests/test_housekeeping.py`

Environment: Linux, Python 3.13.18, Node 22.24.0. Full suite: 25 passed (8 earlier, 17 new), one adapter warning. Vite production build passed.

| Test | Classification | Expected and observed | Result |
|---|---|---|---|
| `test_only_housekeeping_changes_rooms` | API / data integration | 401 without a session, 403 for receptionist and manager. No change and no history row. | Pass |
| `test_cleaning_transitions` | API / data integration | All nine from/to pairs. Three are accepted with a history row and audit event. Six return 400 and change nothing. | Pass |
| `test_block_and_return` | API / data integration | A reason is required and a past end date is refused. The room is Clean and OutOfOrder together. Returning it sets Dirty. | Pass |
| `test_block_never_expires_by_itself` | API with controlled clock | The room stays blocked after its expected end date. | Pass |
| `test_occupied_inactive_and_unknown_rooms` | API / data integration | Occupied and inactive rooms are refused and unchanged. An unknown room returns 404. | Pass |
| `test_assignment_rule` | Data integration | Wrong type, inactive, blocked, unready and occupied rooms are refused. An inspected free room is accepted. | Pass |
| `test_checkout_marks_room_dirty` | Data integration | The room becomes Dirty with a SYSTEM history row. A rollback leaves both unchanged. | Pass |
| `test_block_warns_when_bookings_need_the_room` | API / data integration | The block is saved with a warning and the booking stays Confirmed. | Pass |
| `test_history_view` | API / data integration | Newest first, with actor and old and new values. | Pass |

**Room transitions compared with the API**

| From | To Dirty | To Clean | To Inspected |
|---|---|---|---|
| Dirty | 400 | 200 | 400 |
| Clean | 200 | 400 | 200 |
| Inspected | 400 | 400 | 400 |

**Browser check by the agent (Chromium).** The Housekeeping link appears for housekeeping only. Inspection, return to cleaning, block, past-date refusal, history and return to service worked. No page errors, and no sideways scrolling at 390 px.

**Not yet tested.** Real check-in and check-out, because v0.7.0 is not merged. The tests create stays directly.

### Student verification — v0.9.0

- Owner: Zein A. Sunoqrot
- Environment: macOS, Python 3.11
- Automated tests: 25 passed, 1 warning in 3.16s
- Vite production build: Passed
- Database initialization: Passed
- Browser: The agent repeated its browser check on this local copy. The student's own check is pending
- Pull request: #29
- Peer review: Pending

### v0.10.0 · Operations dashboard

FR-OP-04 · NFR-03 · `python -m pytest -q tests/test_dashboard.py`

Environment: Linux, Python 3.13.18, Node 22.24.0. Full suite: 41 passed (25 earlier, 16 new), one adapter warning. Vite production build passed.

| Test | Classification | Expected and observed | Result |
|---|---|---|---|
| `test_manager_only` | API | 401 without a session, 403 for receptionist and housekeeping, before the dates are read. | Pass |
| `test_invalid_periods` | API | Five invalid periods return 400: equal, reversed, unreadable, impossible and longer than 366 nights. | Pass |
| `test_default_is_the_hotel_day` | API with controlled clock | The default is one night from today in Amman, also just after midnight. | Pass |
| `test_agreed_occupancy_example` | API / data integration | Two usable rooms over two nights with one occupied give 2 / 4 = 50%. | Pass |
| `test_history_decides_past_capacity` | API / data integration | Past capacity follows blocks and deactivation: 6, 5, 4 and 5 rooms. | Pass |
| `test_no_capacity_is_unavailable` | API / data integration | No usable rooms, no records or future nights give no rate. | Pass |
| `test_stays_crossing_the_period` | API / data integration | Early departure, overdue guest and current stay are counted on the correct nights, once per room. | Pass |
| `test_arrivals_and_departures` | API with controlled clock | Only expected guests in the period are counted. A lapsed booking leaves at noon the next day. | Pass |
| `test_readiness_counts_each_active_room_once` | API / data integration | Five counts add up to the active rooms and ignore the period. | Pass |
| `test_revenue_waits_for_billing` | API | Revenue is empty while no billing module is registered. | Pass |
| `test_revenue_from_folio_lines` | API with a stand-in billing module | Two nights at 40.000 and two extras at 2.500 give 85.000. Credits reduce it and future lines wait. | Pass |
| `test_dashboard_changes_nothing` | API / data integration | No audit or history rows are added. | Pass |

**Independent tally of a sample week.** Records written directly to a temporary database, 24 to 31 December 2026, six usable rooms.

| Room | Stay | Nights in the period |
|---|---|---:|
| 101 | 25–28 December, checked out | 3 |
| 102 | 27–31 December, in the hotel | 4 |
| 103 | 29–30 December, due today | 1 |
| Total | | 8 of 42 = 19.0% |

The dashboard showed 8 of 42 and 19%, with two expected arrivals and one expected departure, matching the records.

**Browser check by the agent (Chromium).** The Dashboard link appears for the manager only. Today, last seven nights, a chosen period and the invalid-period message worked. No page errors, and no sideways scrolling at 390 px.

**Not yet tested.** Real stays and folio lines, because v0.7.0 and v0.8.0 are not merged. The tests create stays directly and use a stand-in for billing.

### Student verification — v0.10.0

- Owner: Zein A. Sunoqrot
- Local run and browser check: Pending
- Peer review: Pending
