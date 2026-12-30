| Requirement | Implementation | Verification | Status |
|---|---|---|---|
| FR-AU-01 | src/backend/auth.py, StaffAccess.jsx | Valid and invalid login | Tested |
| FR-AU-02 | src/backend/auth.py | Session and role checks | Tested locally; cross-role feature checks pending |
| FR-AU-03 | src/backend/auth.py | Logout and session revocation | Tested |
| NFR-03 | auth.py, core.py | Password hashing and session security | Partially verified |
| NFR-06 | docs/setup.md | Successful local setup | Locally verified |
| FR-CI-01 | src/backend/front_desk.py, FrontDesk.jsx | tests/test_front_desk.py: room rule and one winner per room | Tested with temporary tables; integration pending |
| FR-CI-02 | src/backend/front_desk.py, FrontDesk.jsx | tests/test_front_desk.py: ID result, arrival window, repeat arrival | Tested with temporary tables; integration pending |
| FR-CI-03 | src/backend/front_desk.py, billing.py | tests/test_front_desk.py: checkout and rollback | Tested with temporary tables; integration pending |
| FR-CI-04 | src/backend/front_desk.py | tests/test_front_desk.py: early, on-time and late departure | Tested; policy approval pending |
| NFR-01 | front_desk.py, inventory.py | Simultaneous assignment, failed check-in and failed checkout | Tested for v0.7.0 |
| NFR-04 | front_desk.py, billing.py | Audit and room history records | Tested for v0.7.0 |
