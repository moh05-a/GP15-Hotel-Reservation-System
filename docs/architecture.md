# Hotel Reservation System Architecture

## 1. Overview

The Hotel Reservation System is a web application for one hotel. It covers room availability, guest records, reservations, check-in/check-out, billing, simulated payments, housekeeping and reporting.

It follows a client-server approach with a separate frontend, backend and database. This is a Phase 1 design. Nothing described here has been implemented or deployed.

## 2. Proposed technology stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React + Vite | Guest and staff user interface |
| Backend | Python + FastAPI | Business rules, REST API and internal payment simulation |
| Data access | SQLAlchemy, inside the backend | Transactions and database access |
| Database | SQLite **or** PostgreSQL | Persistent storage |
| Diagrams | PlantUML and Draw.io | Design models |

The stack is provisional. The team has not chosen the database yet.

## 3. C4 Level 1 — System context

Source: [c4-level-1-context.puml](../uml/c4-level-1-context.puml) · [Diagram](../uml/rendered/HotelReservationSystem_Context.svg)

| Person | Uses the system to |
|---|---|
| Guest | Search rooms, book without an account and manage one booking |
| Receptionist | Manage guest records, reservations, check-in, check-out and billing |
| Hotel Manager | Manage room types, rooms and rates, and view reports |
| Housekeeping Staff | Update room cleaning and operational status |

There are no external systems. Payments are simulated inside the Backend API, and there is no bank, SMS or email integration.

## 4. C4 Level 2 — Containers

Source: [c4-level-2-container.puml](../uml/c4-level-2-container.puml) · [Diagram](../uml/rendered/HotelReservationSystem_Container.svg)

| Container | Technology | Responsibility |
|---|---|---|
| Web Frontend | React + Vite | Shows the guest and staff pages. It does not decide permissions, hold time or availability. |
| Backend API | Python + FastAPI + SQLAlchemy | Checks roles and rules, coordinates transactions, applies booking deadlines and simulates payments. |
| Application Database | SQLite or PostgreSQL | Stores staff, sessions, rooms, guests, reservations, stays, billing, room history and audit records. |

The browser calls the API with JSON over HTTPS. Only the API accesses the database.

## 5. C4 Level 3 — Backend components

Source: [c4-level-3-component.puml](../uml/c4-level-3-component.puml) · [Diagram](../uml/rendered/c4-level-3-component.svg)

| Component | Responsibility | Requirements |
|---|---|---|
| Request Handlers | Validate input and call the services | All API requests |
| AuthService | Staff login, sessions, role checks and logout | FR-AU-01–03 |
| RoomManagementService | Room types, rooms, capacity and rates | FR-RM-01–05 |
| AvailabilityService | Room-type capacity for every requested night | FR-AV-01–03 |
| GuestManagementService | Guest records, verified links and history | FR-GS-01–04 |
| BookingService | Holds, confirmation, expiry, NoShow, changes and cancellation | FR-RS-01–06 |
| BookingAccessService | Issues and checks the credentials of one booking | FR-RS-02, FR-RS-04–06 |
| FrontDeskService | Records the ID check, assigns rooms, checks guests in and out | FR-CI-01–04, FR-OP-03 |
| BillingService | Folios, charges, tax and invoices | FR-BL-01–04 |
| PaymentService | Simulated payments, refunds and reversals | FR-BL-05, FR-RS-02 |
| HousekeepingService | Room status changes and history | FR-OP-01–03 |
| DashboardService | Manager metrics | FR-OP-04 |
| Persistence | SQLAlchemy transactions, records and audit | NFR-01, NFR-04 |

Every staff action first passes AuthService. Guest actions on an existing booking need its reference and secret code. The diagram shows the main calls only.

Related models: [domain classes](../uml/class_domain.puml), [billing and front-desk classes](../uml/class_billing.puml), [staff ERD](../uml/erd_hotel.drawio), [room ERD](../uml/erd_rooms.drawio), [guest and stay ERD](../uml/erd_guest.drawio) and [billing ERD](../uml/erd_billing.drawio).

## 6. Proposed deployment

Source: [deployment.puml](../uml/deployment.puml) · [Diagram](../uml/rendered/deployment.svg)

The proposal is one demonstration host. The browser reaches an HTTPS endpoint on port 443, which serves the frontend files and forwards API requests to FastAPI on loopback port 8000. The API then uses **one** of these options:

- **Option A, SQLite:** a local database file.
- **Option B, PostgreSQL:** a database server on port 5432.

The host, ports and database need team agreement.

## 7. Decisions and assumptions

- The system manages one hotel and uses JOD. Rates are nightly, per room type. Tax is configurable.
- Frontend and backend are separate, so the backend can enforce every rule.
- Payment simulation is a component inside the API, not an external gateway. This matches the [requirements](requirements.md) and keeps card data out of the system.
- Check-in and check-out each commit as one transaction. A failure leaves no partial stay, folio or room update.

**Open:** database choice, the locking strategy that depends on it, hosting, and session settings. Billing decisions are listed in the [billing rules](billing_rules.md).
