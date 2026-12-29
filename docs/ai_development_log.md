## v0.1.0 — Staff Access

- Owner: Anas Alseddah
- Agent: OpenAI Codex
- Prompt: [Implementation prompt](../prompts/v0.1.0-implementation.md)
- Implementation: FastAPI backend, SQLite database,
  React frontend and staff authentication.
- Student verification: Six automated tests passed,
  production build passed, and browser tests passed.
- Correction: Reconciled the .gitignore changes with
  the existing repository.
-Merged via PR #22 and tagged v0.1.0.
- Design decision requiring review: Integer identifiers
  versus UUID identifiers in Phase 1.
  ## v0.2.0 — Rooms and Rates

- Owner: Anas Alseddah
- Agent: OpenAI Codex
- Prompt: [Implementation prompt](../prompts/v0.2.0-implementation.md)
- Implementation: Room inventory models, management API,
  manager interface and validation.
- Student verification: Eight automated tests passed.
  Frontend build and browser tests passed.
- Documentation: Preserved existing Phase 1 documentation
  and reconciled conflicting documentation patches manually.
- Peer review and publication: Pending.

## v0.9.0 — Housekeeping and Room Readiness

- Owner: Zein A. Sunoqrot
- Agent: Claude (Anthropic)
- Prompt: [Implementation prompt](../prompts/v0.9.0-implementation.md)
- Implementation: Housekeeping API and screen, room history,
  assignment rule for check-in and the automatic Dirty update for check-out.
- Agent verification: 25 automated tests passed (17 new),
  frontend build and browser check passed.
- Student verification: 25 tests and the build passed on the student's Mac.
  The student's own browser check is pending.
- Pull request: [#29](https://github.com/moh05-a/Hotel-Reservation-System/pull/29), peer review pending.

## v0.10.0 — Operations Dashboard

- Owner: Zein A. Sunoqrot
- Agent: Claude (Anthropic)
- Prompt: [Implementation prompt](../prompts/v0.10.0-implementation.md)
- Implementation: Manager dashboard API and screen for occupancy,
  arrivals, departures, revenue and room readiness.
- Agent verification: 41 automated tests passed (16 new),
  frontend build, browser check and a manual tally passed.
- Limitation: Revenue is unavailable until v0.8.0 provides folio lines.
- Student verification: Pending.
- Peer review and publication: Pending.

## Phase 1 corrections — December 2026

A correction proposal for the whole design was prepared with OpenAI Codex and shared with the team as a ZIP. The team plan then assigned each owner the parts for their own increments.

| Owner | Increments | Main changes | Pull request | AI record |
|---|---|---|---|---|
| Yousef Taha | 4–6 | Domain model, guest ERD, booking rules, booking use cases | [#20](https://github.com/moh05-a/Hotel-Reservation-System/pull/20), merged | Owner to confirm |
| Anas Alseddah | 1–3 | Staff inheritance, sessions, staff ERD, staff and room use cases | [#21](https://github.com/moh05-a/Hotel-Reservation-System/pull/21), merged | Owner to confirm |
| Mohammad Ameerah | 7–8 | Billing model, check-in/check-out, C4 and deployment | [#24](https://github.com/moh05-a/Hotel-Reservation-System/pull/24), merged | Owner to confirm |
| Zein A. Sunoqrot | 9–10 | Room conditions, dashboard, shared documentation | [#26](https://github.com/moh05-a/Hotel-Reservation-System/pull/26), merged | Claude · [Task record](../prompts/phase1-corrections.md) |

### Increments 9–10 and shared documentation

- Owner: Zein A. Sunoqrot
- Agent: Claude (Anthropic)
- Prompt: [Phase 1 correction record](../prompts/phase1-corrections.md)
- Problems found: One room status mixed cleaning, maintenance and occupancy. The design used two roles that do not exist and let the manager change room status, against the RBAC matrix. The dashboard had no `401` case. The traceability matrix covered five of 40 requirements.
- Corrections: Separate cleaning and operational status, occupancy derived from an active stay, approved roles only, before/after values in room history, and earned revenue separated from advance payments.
- Checks by the agent: Diagrams rendered, local links and use case IDs checked, all 40 requirement IDs present.
- Student verification: Pending.
- Peer review: No written review is recorded on PR #26.

## Phase 1 design checkpoints — November 2026

| Tag | Agent and prompt | Pull request |
|---|---|---|
| `v0.1.0-design` | ChatGPT · [Staff access](../prompts/v0.1.0-design.md) | [#17](https://github.com/moh05-a/Hotel-Reservation-System/pull/17) |
| `v0.2.0-design` | ChatGPT · [Rooms and rates](../prompts/v0.2.0-design.md) | [#18](https://github.com/moh05-a/Hotel-Reservation-System/pull/18) |
| `v0.3.0-design` | ChatGPT · [Availability](../prompts/v0.3.0-design.md) | [#19](https://github.com/moh05-a/Hotel-Reservation-System/pull/19) |
| `v0.4.0-design` | ChatGPT · [Guest records](../prompts/v0.4.0-design.md) | [#9](https://github.com/moh05-a/Hotel-Reservation-System/pull/9) |
| `v0.5.0-design` | ChatGPT · [Reservation creation](../prompts/v0.5.0-design.md) | [#10](https://github.com/moh05-a/Hotel-Reservation-System/pull/10) |
| `v0.6.0-design` | ChatGPT · [Booking management](../prompts/v0.6.0-design.md) | [#16](https://github.com/moh05-a/Hotel-Reservation-System/pull/16) |
| `v0.7.0-design` | ChatGPT · [Front desk](../prompts/v0.7.0-design.md) | [#13](https://github.com/moh05-a/Hotel-Reservation-System/pull/13) |
| `v0.8.0-design` | ChatGPT · [Billing](../prompts/v0.8.0-design.md) | [#15](https://github.com/moh05-a/Hotel-Reservation-System/pull/15) |
| `v0.9.0-design` | Gemini · [Housekeeping](../prompts/v0.9.0-design.md) | [#11](https://github.com/moh05-a/Hotel-Reservation-System/pull/11) |
| `v0.10.0-design` | Gemini · [Dashboard](../prompts/v0.10.0-design.md) | [#12](https://github.com/moh05-a/Hotel-Reservation-System/pull/12) |

These prompt files describe the original checkpoints, so some of their decisions were changed by the corrections above.
