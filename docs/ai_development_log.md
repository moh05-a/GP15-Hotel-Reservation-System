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

## v0.3.0 — Availability Search

- Owner: Anas Alseddah
- Agent: OpenAI Codex
- Prompt: [Implementation prompt](../prompts/v0.3.0-implementation.md)
- Implementation: Public availability search, date validation,
  nightly inventory calculations and React search interface.
- Student verification: Ten automated tests passed.
  Production build and browser tests passed.
- Performance: 100 measured requests, median 84.00 ms,
  p95 104.46 ms and maximum 111.62 ms.
- Documentation: Reconciled shared documentation manually
  while preserving previous team contributions.
- Peer review, booking integration and publication: Pending.

## v0.4.0 — Guest Records and History

- Owner: Yousef Taha
- Agent: OpenAI Codex
- Prompt: [Implementation prompt](../prompts/v0.4.0-implementation.md)
- Implementation: Guest management API, private guest directory,
  contact updates, verified linking and history.
- Correction: Registered the guest API and frontend page after PR #25.
- Student verification: Twelve automated tests passed.
  Production build, guest creation, search and contact updates passed.
- History and linking tests use synthetic reservation and stay records.
- Peer review and publication: Pending.

## v0.5.0 — Reservation Creation and Simulated Payments

- Owner: Yousef Taha
- Agent: OpenAI Codex
- Prompt: [Implementation prompt](../prompts/v0.5.0-implementation.md)
- Implementation: Reservation holds, simulated payments,
  expiry management, payment recovery and booking interface.
- Student verification: Nineteen automated tests passed.
  Production build and successful browser booking passed.
- Student-requested UI refinement: Added read-only demo card
  details and changed the button label to Go to payment.
- No real card data is collected, transmitted or stored.
- Peer review and publication: Pending.

## v0.6.0 — Booking Management

- Owner: Yousef Taha
- Agent: OpenAI Codex
- Prompt: [Implementation prompt](../prompts/v0.6.0-implementation.md)
- Implementation: Secure booking lookup, date changes,
  cancellation, simulated refunds and NoShow handling.
- Student verification: All 31 automated tests passed.
- Manual browser verification: Booking lookup, modification,
  additional payment and cancellation with refund passed.
- Performance: Availability search and booking lookup met
  the two-second target under synthetic benchmark conditions.
- Peer review and publication: Pending.

## v0.7.0 — Arrival and departure

- Owner: Mohammad Ameerah
- Agent: Claude Code (Claude Opus 5.6)
- Prompt: [Implementation prompt](../prompts/v0.7.0-implementation.md)
- Implementation: Front desk API and screen, minimum folio, 40 tests and [rules](front_desk_rules.md).
- Integration: Temporary room and booking tables were replaced by the shared `inventory.py`. Demo bookings are in `src/backend/demo.py`.
- Corrections from the team review: check-in needs the current booking version, an overdue guest keeps the room in the availability count, and settings and missing folios are checked.
- Shared change: `inventory.py`, for Anas to review.
- Student review, peer review, PR merge and tag: Pending.

## v0.8.0 — Billing and simulated payments

- Owner: Mohammad Ameerah
- Agent: Claude Code (Claude Opus 5.6)
- Prompt: [Implementation prompt](../prompts/v0.8.0-implementation.md)
- Implementation: Folio totals, extras, credits, invoices, additional payments, refunds, payment review and 36 tests. Payment records reuse `payments.py` from v0.5.0.
- Corrections: a retried payment that had been reversed is reported as reversed. An uncertain date-change payment is returned if the dates were never changed. Invoices keep the paid amount at issue.
- Second review: check-out saves the final tax and total. Every refund request is saved with its result. A refund must match the amount shown. The screen keeps a request ID until it gets a clear answer.
- Third review: a refund whose settlement failed was shown as refunded after a retry. It is now shown as pending until it is settled.
- Design: `seq_billing.puml` and `state_payment.puml` now show refunds and reversals as separate transactions.
- Test check: Six faults were added on purpose, one at a time. The tests caught each one.
- Student review, peer review, PR and tag: Pending.

## v0.9.0 — Housekeeping and Room Readiness

- Owner: Zein A. Sunoqrot
- Agent: Claude (Anthropic)
- Prompt: [Implementation prompt](../prompts/v0.9.0-implementation.md)
- Implementation: Housekeeping API and screen, room history,
  assignment rule for check-in and the automatic Dirty update for check-out.
- Agent verification: 25 automated tests passed (17 new),
  frontend build and browser check passed.
- Integration with v0.1.0–v0.8.0: Claude merged the newer modules and
  corrected the findings of a teammate's review. The front desk now uses
  the housekeeping room rule, and the room-shortage warning stays visible.
  120 automated tests and the frontend build passed.
- Student verification: 25 tests and the build passed on the student's Mac
  before integration. The integrated version is pending.
- Pull request: #29, approval pending.

## v0.10.0 — Operations Dashboard

- Owner: Zein A. Sunoqrot
- Agent: Claude (Anthropic)
- Prompt: [Implementation prompt](../prompts/v0.10.0-implementation.md)
- Implementation: Manager dashboard API and screen for occupancy,
  arrivals, departures, revenue and room readiness.
- Agent verification: 41 automated tests passed (16 new),
  frontend build, browser check and a manual tally passed.
- Integration with v0.1.0–v0.9.0: Claude corrected the findings of a
  teammate's review. Occupancy starts at the recorded check-in, revenue comes
  from real folio lines and an extreme date returns 400. It also added the
  optional items: a front desk shortage warning, room history for the manager
  and overdue departures.
  143 automated tests and the frontend build passed.
- Student verification: 41 tests and the build passed on the student's Mac
  before integration. The integrated version is pending.
- Pull request: #30, approval pending.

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
