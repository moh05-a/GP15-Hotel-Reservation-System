# Hotel Reservation System

**Group 15** · Software Engineering (CS13477) · Fall 2026  
Princess Sumaya University for Technology · Instructor: Dr. Samer El Kababji

## Overview

A web application for one hotel. Guests search for a room type and book it without an account. Staff manage rooms, guest records, stays, billing, housekeeping and daily reports. Amounts are in JOD and all payments are simulated.

## Technology stack

- **Frontend:** React and Vite
- **Backend:** Python and FastAPI
- **Database:** SQLAlchemy with SQLite in v0.1.0. The [architecture](docs/architecture.md) keeps PostgreSQL as an alternative until the team confirms the choice.
- **Testing:** pytest

## Current status

- **Phase 1:** ten design checkpoints are merged and tagged, followed by corrections to the design.
- **Phase 2:** v0.1.0 is merged and tagged. v0.2.0 implements room types, physical rooms, capacity, nightly rates and role-based inventory management. Automated and browser tests passed locally; peer review is pending. v0.9.0 adds the housekeeping screen, room history and the check-in readiness rule; it is tested locally and awaits check-in integration and peer review. v0.10.0 adds the manager dashboard for occupancy, arrivals, departures, revenue and room readiness; revenue appears once billing (v0.8.0) is merged.

Setup instructions: [docs/setup.md](docs/setup.md) · Test results: [docs/testing.md](docs/testing.md)

## Architecture and diagrams

| Topic | Documents and diagrams |
|---|---|
| Architecture | [Architecture](docs/architecture.md) · [context](uml/rendered/HotelReservationSystem_Context.svg) · [containers](uml/rendered/HotelReservationSystem_Container.svg) · [components](uml/rendered/c4-level-3-component.svg) · [deployment](uml/rendered/deployment.svg) |
| Requirements | [Requirements](docs/requirements.md) · [project description](docs/project_description.md) · [traceability matrix](docs/traceability_matrix.md) |
| Domain model | [Domain classes](uml/rendered/class_domain.svg) · [staff](uml/rendered/class_staff.svg) · [guests](uml/rendered/class_guest.svg) · [billing](uml/rendered/class_billing.svg) |
| Data model | [Staff ERD](uml/rendered/erd_hotel.svg) · [guest and stay ERD](uml/rendered/erd_guest.svg) · [billing ERD](uml/rendered/erd_billing.svg) · [room ERD source](uml/erd_rooms.drawio) |
| Use cases | [Staff and rooms](uml/rendered/use_case_staff.svg) · [booking](uml/rendered/use_case_booking.svg) · [stays, billing and operations](uml/rendered/use_case_operations.svg) |
| Behavior | [Staff login](uml/rendered/seq_auth.svg) · [check-in and check-out](uml/rendered/seq_checkin_checkout.svg) · [billing](uml/rendered/seq_billing.svg) · [room conditions](uml/rendered/state_room.svg) · [dashboard](uml/rendered/seq_dashboard.svg) |

All editable PlantUML and Draw.io sources are in [uml](uml/).

## Repository structure

| Folder | Content |
|---|---|
| [docs](docs/) | Requirements, designs, plan, setup, tests, traceability and AI log |
| [uml](uml/) | Editable diagrams, with exports in [uml/rendered](uml/rendered/) |
| [prompts](prompts/) | AI task records for each version |
| [src](src/) | Backend and frontend code |
| [tests](tests/) | Automated tests |
| [config](config/) | Example configuration |
| [data](data/) | Local database location |

## Incremental development

The system is built in ten increments. Each has a design tag (`v0.1.0-design` to `v0.10.0-design`) and a working version, followed by the integrated release v1.0.0. See the [incremental development plan](docs/incremental_development_plan.md).

## Team and contributions

| Student | ID | Increments | Commits |
|---|---|---|---:|
| Anas Alseddah | 20231119 | 1–3 · Staff access, rooms, availability | 30 |
| Yousef Taha | 20230981 | 4–6 · Guest records, reservations | 24 |
| Mohammad Ameerah | 20230153 | 7–8 · Front desk, billing, architecture | 16 |
| Zein A. Sunoqrot | 20221028 | 9–10 · Housekeeping, dashboard, shared documentation | 16 |

Counts include merge commits and cover the 86 commits on `main` at `61b9390` (28 December 2026). They will be updated for the final release.
