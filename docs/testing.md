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