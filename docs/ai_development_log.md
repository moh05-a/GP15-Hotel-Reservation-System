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
- Peer review and publication: Pending.
- Design decision requiring review: Integer identifiers
  versus UUID identifiers in Phase 1.

## v0.7.0 — Arrival and departure

- Owner: Mohammad Ameerah
- Agent: Claude Code (Claude Opus 5.6)
- Prompt: [Implementation prompt](../prompts/v0.7.0-implementation.md)
- Implementation: Front desk API and screen, minimum folio, 28 tests and [rules](front_desk_rules.md).
- Corrections: Two tests outlived the staff session. Refusing a mismatched ID wrongly required a room.
- Temporary part: `src/backend/inventory.py` stands in for the v0.2.0–v0.6.0 tables.
- Student review, peer review, PR and tag: Pending.
