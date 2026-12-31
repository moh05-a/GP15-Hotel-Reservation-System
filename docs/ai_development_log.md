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
