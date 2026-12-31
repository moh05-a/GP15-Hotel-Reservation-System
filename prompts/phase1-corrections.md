# Phase 1 Corrections — AI-Assisted Design Record

**Scope:** Corrections to `v0.9.0-design` and `v0.10.0-design`, plus shared documentation  
**Requirements:** FR-OP-01–FR-OP-04, NFR-03, NFR-04; all 34 FRs and six NFRs in the traceability matrix  
**Owner:** Zein A. Sunoqrot  
**Branch:** `docs/zein-phase1-corrections`

## 1. Design Task

Correct the housekeeping and dashboard designs so they agree with the merged work of the other owners, and complete the shared traceability, plan, README and AI log. Documentation and diagrams only, with no application code.

## 2. AI Assistance

Claude (Anthropic) was used on 29 December 2026 to:

- Compare the files on `main` at `61b9390` with the team correction plan and the shared correction ZIP.
- Draft the two design documents and the three diagrams.
- Draft the shared documentation and check its links and IDs.

The correction ZIP was prepared earlier with OpenAI Codex. It was used as a reference and was not copied over the repository, because its README, matrix and AI log link to files that are not on `main`.

## 3. Main Design Decisions

| Before | After | Reason |
|---|---|---|
| One room status with five values | Separate `cleaning_status` and `operational_status` | A room can be `Clean` and `OutOfOrder` together; matches the room class and ERD |
| `Occupied` stored as a room status | Derived from a `CheckedIn` stay | Avoids two records that can disagree |
| Supervisor, Maintenance and Manager change room status | Housekeeping Staff only | Follows the approved RBAC matrix |
| History stores one status before and after | History stores both statuses and the active flag before and after | Needed to calculate past occupancy |
| Dashboard uses a staff token and only `403` | Session cookie with `401` and `403` | Matches the staff authentication design |
| Revenue sources not separated clearly | Earned revenue from dated folio lines; advance payments excluded | Matches the billing rules |

Inspection authority, whether `Clean` is enough, future room blocks and the dashboard formulas stay open for the team.

## 4. Design Files

- `docs/design_v0.9.0_housekeeping.md`, `uml/state_room.puml`
- `docs/design_v0.10.0_dashboard.md`, `uml/seq_dashboard.puml`
- `uml/use_case_operations.puml`
- `docs/traceability_matrix.md`, `docs/incremental_development_plan.md`, `docs/ai_development_log.md`, `README.md`
- Exports in `uml/rendered/`: `state_room.svg`, `seq_dashboard.svg`, `use_case_operations.svg`

## 5. Review and Validation

- Checked by the agent: the three diagrams render, local links resolve, every requirement ID appears once in the matrix, and use case IDs match the diagrams and documents.
- Student verification by Zein: pending.
- Pull request: [#26](https://github.com/moh05-a/Hotel-Reservation-System/pull/26), merged by Anas on 29 December 2026. No written review is recorded on it.

## 6. Prompts Used

The task instructions were Section 4, the shared rules and the PR checklist of the team file `Group15_Phase1_Team_Plan.md`. The Phase 2 plan and the correction ZIP were supplied as context. The messages below are the actual ones, with an English translation.

**Prompt 1 — Check whether corrections are needed**

> هاد كل اشي بتعلق باللي لازم نسويه  
> اتوقع انه لازم تعديلات على phase 1 تاكد انت

*This is everything about what we need to do. I expect Phase 1 needs changes; please verify.*

**Prompt 2 — Approve preparing the files**

> يلا

*Go ahead.* This approved the agent's proposal to prepare the ten files and three diagram exports for review, without publishing anything to GitHub.
