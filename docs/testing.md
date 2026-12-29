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
- Local run and browser check: Pending
- Peer review: Pending
