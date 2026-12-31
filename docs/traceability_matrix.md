# Requirements Traceability Matrix

Links each requirement in [requirements.md](requirements.md) to its use case, design, increment, module and check. All 34 functional and six non-functional requirements are listed.

- **Planned:** the requirement has not yet been verified at its working checkpoint.
- **Other statuses** reflect the verification results recorded in [testing.md] through v0.6.0.
- Planned modules are proposed file names under `src/backend/` and `src/frontend/src/`. Update them to the real paths when each increment is merged.

## Staff access — v0.1.0 · Anas Alseddah

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-AU-01 | UC-AU-01 | [staff_auth_design.md](staff_auth_design.md), [seq_auth.puml](../uml/seq_auth.puml) | 1 | `src/backend/auth.py`, `src/frontend/src/StaffAccess.jsx` | Valid and invalid login | Tested |
| FR-AU-02 | UC-AU-02 | [staff_auth_design.md](staff_auth_design.md), [class_staff.puml](../uml/class_staff.puml) | 1 | `src/backend/auth.py` | Session and role checks | Tested locally; cross-role feature checks pending |
| FR-AU-03 | UC-AU-03 | [seq_auth.puml](../uml/seq_auth.puml) | 1 | `src/backend/auth.py` | Logout and session revocation | Tested |

## Rooms and rates — v0.2.0 · Anas Alseddah

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-RM-01 | UC-RM-01 | [room_management_design.md](room_management_design.md), [class_rooms.puml](../uml/class_rooms.puml) | 2 | `rooms.py`, `Rooms.jsx` | Create and update a type; reject zero capacity | Tested locally |
| FR-RM-02 | UC-RM-02 | [room_management_design.md](room_management_design.md), [erd_rooms.drawio](../uml/erd_rooms.drawio) | 2 | `rooms.py`, `Rooms.jsx` | Add, update and safely deactivate a room; inactive rooms cannot be assigned | Tested locally; stay integration pending |
| FR-RM-03 | UC-RM-03 | [room_management_design.md](room_management_design.md), [class_rooms.puml](../uml/class_rooms.puml) | 2 | `rooms.py`, `Rooms.jsx` | Accept a zero rate, reject a negative one; confirmed prices stay unchanged | Tested locally; booking integration pending |
| FR-RM-04 | UC-RM-04 | [room_management_design.md](room_management_design.md), [use_case_staff.puml](../uml/use_case_staff.puml) | 2 | `rooms.py`, `Rooms.jsx` | Each staff role sees the correct types, rooms and rates | Tested locally |
| FR-RM-05 | UC-RM-01, UC-RM-02 | [room_management_design.md](room_management_design.md), [erd_rooms.drawio](../uml/erd_rooms.drawio) | 2 | `rooms.py`, `Rooms.jsx` | Reject duplicate room numbers and unsafe deactivation | Tested locally; reservation integration pending |

## Availability — v0.3.0 · Anas Alseddah

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-AV-01 | UC-AV-01 | [availability_design.md](availability_design.md), [seq_availability.puml](../uml/seq_availability.puml) | 3 | `availability.py`, `Availability.jsx` | Search with and without a type filter; reject invalid dates and guest counts | Tested locally |
| FR-AV-02 | UC-AV-01 | [availability_design.md](availability_design.md), [availability_scenarios.md](availability_scenarios.md) | 3 | `availability.py`, `Availability.jsx` | Exclude a type that is too small or sold out on one night | Tested locally |
| FR-AV-03 | UC-AV-01 | [availability_design.md](availability_design.md), [availability_scenarios.md](availability_scenarios.md) | 3 | `availability.py`, `Availability.jsx` | Count live holds, ignore expired ones, allow adjacent stays | Tested locally; booking integration pending |

## Guest records — v0.4.0 · Yousef Taha

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-GS-01 | UC-RS-01, UC-GS-05 | [use_cases_guest.md](use_cases_guest.md), [erd_guest.drawio](../uml/erd_guest.drawio) | 4 | `guests.py`, `Guests.jsx` | Every reservation has one guest record and needs no account | Tested locally; account-free booking verified |
| FR-GS-02 | UC-GS-02, UC-GS-03 | [use_cases_guest.md](use_cases_guest.md), [class_guest.puml](../uml/class_guest.puml) | 4 | `guests.py`, `Guests.jsx` | Staff edits persist; a booking code cannot open a profile | Tested locally |
| FR-GS-03 | UC-GS-01, UC-GS-05, UC-GS-06 | [use_cases_guest.md](use_cases_guest.md), [use_case_guest.puml](../uml/use_case_guest.puml) | 4 | `guests.py`, `Guests.jsx` | Two guests with one name stay separate until verified | Tested locally |
| FR-GS-04 | UC-GS-04 | [use_cases_guest.md](use_cases_guest.md), [erd_guest.drawio](../uml/erd_guest.drawio) | 4 | `guests.py`, `Guests.jsx` | History shows only the verified guest’s bookings and stays | Tested locally using synthetic stay records |

## Reservation creation — v0.5.0 · Yousef Taha

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-RS-01 | UC-RS-01 | [booking_rules.md](booking_rules.md), [use_case_booking.puml](../uml/use_case_booking.puml) | 5 | `booking.py`, `Booking.jsx` | A repeated request creates one five-minute hold and no room assignment | Tested locally |
| FR-RS-02 | UC-RS-02 | [booking_rules.md](booking_rules.md), [seq_booking.puml](../uml/seq_booking.puml) | 5 | `booking.py`, `Booking.jsx` | A decline keeps the deadline; the code is shown once, after commit | Tested locally |
| FR-RS-03 | UC-RS-01, UC-RS-02, UC-RS-03, UC-RS-07 | [booking_rules.md](booking_rules.md), [state_reservation.puml](../uml/state_reservation.puml) | 5 | `booking.py`, `Booking.jsx` | Two simultaneous requests for the last unit: at most one wins | Tested locally |

## Booking management — v0.6.0 · Yousef Taha

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-RS-04 | UC-RS-04 | [use_cases_booking_management.md](use_cases_booking_management.md), [seq_view_booking.puml](../uml/seq_view_booking.puml) | 6 | `booking_changes.py`, `BookingChanges.jsx` | Reject a wrong code; a valid pair opens one booking only | Tested locally |
| FR-RS-05 | UC-RS-05 | [use_cases_booking_management.md](use_cases_booking_management.md), [seq_modify_booking.puml](../uml/seq_modify_booking.puml) | 6 | `booking_changes.py`, `BookingChanges.jsx` | Test the 24-hour limit; a failed change keeps the original booking | Tested locally |
| FR-RS-06 | UC-RS-03, UC-RS-06 | [use_cases_booking_management.md](use_cases_booking_management.md), [seq_cancel_booking.puml](../uml/seq_cancel_booking.puml) | 6 | `booking_changes.py`, `BookingChanges.jsx` | Test full refund, no refund and refusal after 14:00 | Tested locally |

## Check-in and check-out — v0.7.0 · Mohammad Ameerah

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-CI-01 | UC-CI-01 | [seq_checkin_checkout.puml](../uml/seq_checkin_checkout.puml), [erd_guest.drawio](../uml/erd_guest.drawio) | 7 | `front_desk.py`, `FrontDesk.jsx` | Assign a suitable room; two stays cannot take the same room | Tested locally; peer review pending |
| FR-CI-02 | UC-CI-01 | [seq_checkin_checkout.puml](../uml/seq_checkin_checkout.puml), [activity_checkin_checkout.puml](../uml/activity_checkin_checkout.puml) | 7 | `front_desk.py`, `FrontDesk.jsx` | Refuse check-in without a recorded ID match | Tested locally; peer review pending |
| FR-CI-03 | UC-CI-02 | [seq_checkin_checkout.puml](../uml/seq_checkin_checkout.puml), [activity_checkin_checkout.puml](../uml/activity_checkin_checkout.puml) | 7 | `front_desk.py`, `FrontDesk.jsx` | Stay, folio and `Dirty` room are saved together or not at all | Tested locally; peer review pending |
| FR-CI-04 | UC-CI-02 | [billing_rules.md](billing_rules.md), [seq_checkin_checkout.puml](../uml/seq_checkin_checkout.puml) | 7 | `front_desk.py`, `FrontDesk.jsx` | Early, on-time and late check-out cases | Tested locally; policy approval pending |

## Billing — v0.8.0 · Mohammad Ameerah

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-BL-01 | UC-CI-01, UC-BL-01 | [billing_rules.md](billing_rules.md), [class_billing.puml](../uml/class_billing.puml) | 8 | `billing.py`, `Billing.jsx` | Two nights at 40.000 give 80.000 JOD | Tested locally; peer review pending |
| FR-BL-02 | UC-BL-02 | [billing_rules.md](billing_rules.md), [erd_billing.drawio](../uml/erd_billing.drawio) | 8 | `billing.py`, `Billing.jsx` | A repeated request adds one line; a closed folio refuses charges | Tested locally; peer review pending |
| FR-BL-03 | UC-BL-01, UC-BL-03 | [billing_rules.md](billing_rules.md), [class_billing.puml](../uml/class_billing.puml) | 8 | `billing.py`, `Billing.jsx` | Compare subtotal, tax and total with a manual calculation | Tested locally; tax rate approval pending |
| FR-BL-04 | UC-BL-03 | [billing_rules.md](billing_rules.md), [seq_billing.puml](../uml/seq_billing.puml) | 8 | `billing.py`, `Billing.jsx` | Invoice lines are correct and an issued invoice never changes | Tested locally; peer review pending |
| FR-BL-05 | UC-RS-02, UC-BL-04 | [billing_rules.md](billing_rules.md), [state_payment.puml](../uml/uml/state_payment.puml) | 5, 8 | `payments.py`, `billing.py`, `Billing.jsx` | Decline, late success, reversal, refund and repeated request | Tested locally; peer review pending |

## Housekeeping — v0.9.0 · Zein A. Sunoqrot

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-OP-01 | UC-RM-04, UC-OP-01 | [design_v0.9.0_housekeeping.md](design_v0.9.0_housekeeping.md), [state_room.puml](../uml/state_room.puml) | 9 | `housekeeping.py`, `Housekeeping.jsx` | Show a room that is `Clean` and `OutOfOrder` together | Tested locally; peer review pending |
| FR-OP-02 | UC-OP-01 | [design_v0.9.0_housekeeping.md](design_v0.9.0_housekeeping.md), [state_room.puml](../uml/state_room.puml) | 9 | `housekeeping.py`, `Housekeeping.jsx` | Allowed changes write history; prohibited changes and other roles change nothing | Tested locally; peer review pending |
| FR-OP-03 | UC-CI-01 | [design_v0.9.0_housekeeping.md](design_v0.9.0_housekeeping.md), [state_room.puml](../uml/state_room.puml) | 7, 9 | `front_desk.py`, `housekeeping.py` | Refuse a blocked, occupied, inactive or unready room | Tested locally with real check-in and check-out; peer review pending |

## Dashboard — v0.10.0 · Zein A. Sunoqrot

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| FR-OP-04 | UC-OP-02 | [design_v0.10.0_dashboard.md](design_v0.10.0_dashboard.md), [seq_dashboard.puml](../uml/seq_dashboard.puml) | 10 | `dashboard.py`, `Dashboard.jsx` | Figures match a manual count of sample records; other roles are denied | Tested locally with real stays and folios; peer review pending |

## Non-functional requirements

| Requirement | Use case | Design | Increment | Module | Check | Status |
|---|---|---|---|---|---|---|
| NFR-01 | UC-RS-01, UC-RS-02, UC-CI-01 | [booking_rules.md](booking_rules.md), [class_domain.puml](../uml/class_domain.puml) | 5, 7 | `booking.py`, `front_desk.py` | Competing holds and room assignments have at most one winner | Tested locally; overdue-stay rule awaiting review by Anas |
| NFR-02 | UC-AV-01, UC-RS-04 | [availability_design.md](availability_design.md), [seq_availability.puml](../uml/seq_availability.puml) | 3, 6 | `availability.py`, `booking_changes.py` | Time search and lookup against the two-second target, once the workload is agreed | Search and lookup benchmarks passed under local synthetic load |
| NFR-03 | UC-AU-01 to 03, UC-RS-02, UC-RS-04 | [staff_auth_design.md](staff_auth_design.md), [class_staff.puml](../uml/class_staff.puml) | 1, 5, 6 | `src/backend/auth.py`, `src/backend/core.py`, `booking.py`, `booking_changes.py` | Password hashing and session security; booking codes and attempt limits | Partially verified; booking-code isolation, throttling and verified reissue tested |
| NFR-04 | UC-RS-05, UC-CI-01, UC-CI-02, UC-BL-04, UC-OP-01 | [staff_auth_design.md](staff_auth_design.md), [erd_hotel.drawio](../uml/erd_hotel.drawio), [design_v0.9.0_housekeeping.md](design_v0.9.0_housekeeping.md) | 1–10 | `src/backend/core.py` and each feature module | Trace a booking change, payment and room change to its actor, time and outcome | Planned |
| NFR-05 | UC-AV-01, UC-RS-01, UC-RS-02, UC-CI-01, UC-OP-01 | [use_case_booking.puml](../uml/use_case_booking.puml), [use_case_operations.puml](../uml/use_case_operations.puml) | 1–10 | React screens | Complete guest and staff tasks in the browser without guest registration | Partially verified; guest search, booking, modification and cancellation demonstrated |
| NFR-06 | Scenario: teammate starts from a clean clone | [setup.md](setup.md), [deployment.puml](../uml/deployment.puml) | 1, final | [setup.md](setup.md) | Successful local setup | Locally verified |

## Where the use cases are defined

| IDs | Source |
|---|---|
| UC-AU-01–03, UC-RM-01–04 | [use_case_staff.puml](../uml/use_case_staff.puml) |
| UC-AV-01, UC-RS-01–03, UC-RS-07 | [requirements.md, Section 11](requirements.md), [use_case_booking.puml](../uml/use_case_booking.puml) |
| UC-GS-01–06 | [use_cases_guest.md](use_cases_guest.md), [use_case_guest.puml](../uml/use_case_guest.puml) |
| UC-RS-04–06 | [use_cases_booking_management.md](use_cases_booking_management.md), [use_case_booking_management.puml](../uml/use_case_booking_management.puml) |
| UC-CI-01–02, UC-BL-01–04 | [use_case_operations.puml](../uml/use_case_operations.puml), IDs pending confirmation by Mohammad |
| UC-OP-01–02 | [design_v0.9.0_housekeeping.md](design_v0.9.0_housekeeping.md), [design_v0.10.0_dashboard.md](design_v0.10.0_dashboard.md), [use_case_operations.puml](../uml/use_case_operations.puml) |