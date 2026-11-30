I have completed the implementation of Change Request CR-002 (Event Modification Authorization) in accordance with the approved implementation plan and architecture constraints (`API -> Service -> Repository`).

### Changed Files & TASK Mapping:
- **TASK-01**:
  - `campusflow/errors.py`: Added `AuthorizationError`.
  - `campusflow/repository.py`: Added `update_event(event_id, title, capacity)` method.
- **TASK-02**:
  - `campusflow/service.py`: Implemented `update_event(...)` enforcing strict service-layer authorization (verifying database `event.owner_id` against `actor_id` and checking `actor_role == "ADMIN"`), preventing client-supplied owner spoofing, and validating event business rules (title not empty, capacity > 0, and capacity >= active registrations).
- **TASK-03**:
  - `campusflow/api.py`: Exposed `PATCH /events/{event_id}` parsing `X-User-Id` and `X-User-Role` headers and mapping `AuthorizationError` to HTTP `403 Forbidden`, `EventNotFoundError` to HTTP `404`, and `InvalidEventError` to HTTP `400`.
- **TASK-04**:
  - `tests/product/test_cr_002_authorization.py`: Added comprehensive unit and integration tests covering AC-CR002.1 through AC-CR002.4 and edge cases.

### Verification Results:
- `python3 -m pytest`: Passed successfully (58 tests passed).
- `python3 -m ruff check ...`: Passed successfully with zero lint/formatting issues.