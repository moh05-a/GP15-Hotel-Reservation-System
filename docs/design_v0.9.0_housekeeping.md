# Increment 9 Design — Housekeeping & Room Readiness (`v0.9.0-design`)

**Owner:** Zein A. Sunoqrot  
**Requirements:** `FR-OP-01`, `FR-OP-02`, `FR-OP-03`, `NFR-04`  
**Diagrams:** [state_room.puml](../uml/state_room.puml) ([rendered](../uml/rendered/state_room.svg)), [use_case_operations.puml](../uml/use_case_operations.puml) ([rendered](../uml/rendered/use_case_operations.svg))  
**Status:** Phase 1 correction, pending review by Mohammad (Increment 7) and Anas (Increments 2–3). Section 8 lists what is still open.

## 1. Room conditions

A room has **two independent status fields** and an active flag. They match the [room management design](room_management_design.md).

| Field | Values | Meaning |
|---|---|---|
| `cleaning_status` | `Dirty`, `Clean`, `Inspected` | Housekeeping progress |
| `operational_status` | `InService`, `OutOfOrder` | Whether the room can be used at all |
| `is_active` | true / false | Whether the room is part of the hotel inventory (Increment 2) |

- A room can be `Clean` **and** `OutOfOrder` together. Blocking a room does not change its cleaning value.
- **`Occupied` is not a stored room status.** A room is occupied when it has a `CheckedIn` stay. Storing it again could contradict the stay record.
- These names correspond to the stored values `DIRTY`, `CLEAN`, `INSPECTED`, `IN_SERVICE` and `OUT_OF_ORDER` in `uml/class_rooms.puml` and `uml/erd_rooms.drawio`.

## 2. Who can change what

Only the three approved staff roles exist. Permissions follow the [RBAC matrix](staff_auth_design.md) and are checked by the backend.

| Actor | Allowed |
|---|---|
| Housekeeping Staff | Change `cleaning_status` and `operational_status` using the transitions below |
| Hotel Manager | View rooms, manage room records and `is_active` (UC-RM-02). Cannot change cleaning or operational status |
| Receptionist | View rooms. Affects a room only through check-in and check-out |
| System | Sets `Dirty` automatically at check-out |

The earlier version named *Supervisor* and *Maintenance* as actors. They are not approved roles and were removed. **Who may record an inspection is still open.** Until the team decides, the design assumes a permitted Housekeeping Staff member.

## 3. Allowed transitions

| Field | From → To | Actor | Rule |
|---|---|---|---|
| Cleaning | `Dirty` → `Clean` | Housekeeping Staff | Room is active, `InService` and free |
| Cleaning | `Clean` → `Inspected` | Housekeeping Staff *(authority open)* | Room is active, `InService` and free; check passed |
| Cleaning | `Clean` → `Dirty` | Housekeeping Staff | Room is active, `InService` and free; the check failed or the room needs cleaning again |
| Cleaning | any → `Dirty` | System | Check-out, in the same transaction as the departure |
| Operation | `InService` → `OutOfOrder` | Housekeeping Staff | Room is free. `reason` is mandatory, `expected_end_date` optional. Cleaning value is kept |
| Operation | `OutOfOrder` → `InService` | Housekeeping Staff | Also resets cleaning to `Dirty`, so the normal cycle runs before reuse |

- Everything else is rejected with `400 Bad Request` and changes nothing, for example `Dirty` → `Inspected`, or blocking a room without a reason.
- **Proposed:** the room must be free for these manual changes, and a cleared block resets cleaning to `Dirty`. Mohammad and Anas need to confirm both.
- An expected end date is information only. It never returns a room to service automatically.
- Check-in does not change either status field. It creates a stay, and occupancy follows from that stay.

## 4. Assignment rule at check-in (`FR-OP-03`)

The rule is written once, in `assignment_problem()` in `src/backend/housekeeping.py`. The front desk uses it for the room list and again inside the check-in transaction. A room can be assigned only when **all** of these are true:

1. It belongs to the reserved room type.
2. `is_active` is true.
3. `operational_status` is `InService`.
4. `cleaning_status` is `Inspected`. `Clean` is not enough. Increments 7 and 9 both apply this.
5. It has no active `CheckedIn` stay.

Two requests therefore cannot take the same room. Check-out uses `after_checkout()` from the same file to set `Dirty` and write one SYSTEM history record.

## 5. Room history (`RoomStatusHistory`)

Creating a room and every accepted change add one record. Records are never edited or deleted. A rejected change adds none.

| Attribute | Description |
|---|---|
| `history_id` | Unique identifier |
| `room_id` | Room that changed |
| `changed_at` | UTC timestamp |
| `actor_type` | `STAFF` or `SYSTEM` |
| `staff_id` | Required for `STAFF`, empty for `SYSTEM` |
| `old_cleaning`, `new_cleaning` | Cleaning value before and after |
| `old_operation`, `new_operation` | Operational value before and after |
| `old_active`, `new_active` | Active flag before and after |
| `trigger_event` | For example `ROOM_CREATED`, `CLEANING_UPDATED`, `ROOM_BLOCKED`, `BLOCK_CLEARED`, `AUTO_CHECKOUT` |
| `reason` | Mandatory when a room becomes `OutOfOrder` |
| `expected_end_date` | Optional, for a block |

- Old values are empty only for the creation record.
- Each record stores the full condition, so the dashboard can find a room's condition on a past date. The active flag is included because `Room` keeps only its current value.
- At check-out the room change is recorded as `SYSTEM`. The receptionist who performed the check-out is recorded in `AuditEvent`.

**Example — room 101**

| Event | Actor | Cleaning | Operation |
|---|---|---|---|
| Guest checks out | SYSTEM | `Inspected` → `Dirty` | `InService` |
| Room cleaned | STAFF | `Dirty` → `Clean` | `InService` |
| Broken AC reported | STAFF | `Clean` | `InService` → `OutOfOrder` |
| AC repaired | STAFF | `Clean` → `Dirty` | `OutOfOrder` → `InService` |

After the third event the room is `Clean` and `OutOfOrder` at the same time, and it cannot be assigned.

**Implementation in v0.9.0.** The `room_status_history` table from v0.2.0 is reused. The old and new values are stored as JSON in its `before` and `after` columns. `trigger_event`, `reason` and `expected_end_date` are stored inside `after` as `event`, `reason` and `expected_end`, so no table change was needed.

## 6. UC-OP-01 — Update room condition

| Field | Description |
|---|---|
| **Actor** | Housekeeping Staff |
| **Trigger** | A room was cleaned or checked, needs cleaning again, or must be blocked or returned to service |
| **Precondition** | Staff member is signed in with the Housekeeping Staff role. The room exists and is active |
| **Main flow** | 1. Staff opens the room list and sees both conditions and occupancy. 2. Staff selects a room and a new value, with a reason for a block. 3. Backend checks the role. 4. Backend checks the current values, occupancy and transition. 5. It saves the change and the history record together. 6. Staff sees the updated room. |
| **Alternatives** | No valid session, wrong role, prohibited transition, missing reason or occupied room: reject the request and change nothing. |
| **Postcondition** | The new condition and one history record are stored. The room can be assigned only if it meets Section 4. |

## 7. Requirement coverage

| Requirement | Covered by |
|---|---|
| `FR-OP-01` | Sections 1 and 6; room list also through UC-RM-04 |
| `FR-OP-02` | Sections 2, 3, 5 and 6 |
| `FR-OP-03` | Section 4, applied in UC-CI-01 |
| `NFR-04` | Section 5 |

## 8. Open decisions

| Topic | Decision needed | With |
|---|---|---|
| Inspection authority | Which approved role may record `Inspected` | All |
| Future blocks | Whether an `OutOfOrder` period reduces future room-type inventory, and what happens to existing `Confirmed` reservations. In v0.9.0 a block reduces availability on all nights until it is cleared. Bookings are kept, and a room-shortage warning stays until it is resolved. Housekeeping sees it from v0.9.0, and the front desk and the manager from v0.10.0 | Anas, Mohammad |
| Occupied rooms | Whether cleaning can be recorded, or a block started, during a stay. Proposed: no | Mohammad |
| New rooms | Starting condition. v0.2.0 creates rooms as `Clean` and `InService`, so they need an inspection before first use | Anas |
| Error codes | One shared code for prohibited transitions. v0.9.0 returns `400` for prohibited changes and `422` for unknown values. Booking and check-in conflicts return `409` | Anas |
| Manager and history | The manager may read room history, and v0.10.0 shows it on the dashboard. The manager cannot change a room's condition | All |

The implementation is in `src/backend/housekeeping.py` and `src/frontend/src/Housekeeping.jsx`. Results are in [testing.md](testing.md).
