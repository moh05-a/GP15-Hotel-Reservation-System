# Phase 2 · Test results

**Environment.** Linux, Python 3.12.16, FastAPI 0.141.1, SQLAlchemy 2.1.10, SQLite, pytest 9.2.0, Node 24 and Vite 6.4.6. Each checkpoint used separate temporary storage, explicit demo initialization, npm ci and npm run build. The tests inject the clock through make_app and use FastAPI TestClient. Synthetic records only. The HTTPX adapter emitted one Starlette deprecation warning per suite. No assertion was skipped.

| Candidate | New tests included in this step | Cumulative result |
|---|---|---|
| v0.1.0 | 6 | 6 passed in 1.26 s, one adapter warning. Vite production build passed. |
| v0.7.0 | 28 | 34 passed (28 front desk, 6 staff access), one adapter warning. Vite production build passed. Run with temporary tables for v0.2.0–v0.6.0. |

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

### v0.7.0 · Arrival and departure

FR-CI-01–04 · NFR-01, 04 · `python -m pytest -q tests/test_front_desk.py`

Agent run on 28 December 2026: Windows, Python 3.12, Node 22.20.0. Money is in fils (80000 = 80.000 JOD).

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
| `test_early_departure_needs_confirmation` | API | Reject without confirmation. With it, all booked nights stay charged. | Pass |
| `test_new_charge_must_be_reviewed` | API | Reject checkout if the charges changed after they were shown. | Pass |
| `test_today_and_unknown_records` | API | List current arrivals and stays. Unknown records give 404. | Pass |

**First run:** 32 passed and 2 failed, because the test moved past the eight-hour staff session. The tests now sign in again.

**Agent browser check (headless Chrome, synthetic data):** sign in as desk, refuse a mismatched ID, check in to room 101, check out room 105 with a 20.000 JOD late fee, and find a NoShow booking. All steps showed the expected text with no page errors.

**Pending:** Mohammad's own browser check, Zein's review, and a retest with the real room, guest and booking modules.
