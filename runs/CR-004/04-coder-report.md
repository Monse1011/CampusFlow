I have successfully implemented Change Request **CR-004 (Registration CSV Export)** according to the approved implementation plan and architectural standards (`API -> Service -> Repository`).

### Summary of Changes & TASK Mapping

1. **TASK-01: Repository & Service Layer Methods for CSV Export**
   - **`campusflow/repository.py`**: Added `list_active_registrations(event_id)` query method filtering by `status = 'ACTIVE'` and ordered by `id`.
   - **`campusflow/service.py`**: Implemented `CampusFlowService.export_registrations_csv(event_id, actor_id, actor_role)`:
     - Validates event existence (`EventNotFoundError` -> HTTP 404).
     - Validates actor authorization (requires `actor_id`, allowed only if `actor_id == event.owner_id` or `actor_role.upper() == 'ADMIN'`, else raises `AuthorizationError` -> HTTP 403).
     - Fetches active registrations via the repository.
     - Generates CSV content using `io.StringIO` and `csv.writer` with header `event_id,user_id` plus active registration rows.
     - Mitigates CSV formula injection by prefixing any field starting with `=`, `+`, `-`, or `@` with a single quote (`'`). Excludes secrets or unrelated user data.

2. **TASK-02: API Endpoint Integration**
   - **`campusflow/api.py`**: Added `GET /events/{event_id}/registrations/export` accepting `x-user-id` and `x-user-role` headers.
   - Maps `EventNotFoundError` to `404`, `AuthorizationError` to `403`, and other `CampusFlowError` exceptions to `400`.
   - Returns a `Response` with `media_type="text/csv"` and `Content-Disposition` header.

3. **TASK-03: Automated Test Suite**
   - **`tests/product/test_cr_004_csv_export.py`**: Created comprehensive unit and integration tests covering:
     - Successful export by event owner (`AC-CR004.2`).
     - Successful export by administrator.
     - Rejection of unknown events (`AC-CR004.1`).
     - Rejection of unauthorized users (`403`).
     - Events with no active registrations returning header only.
     - CSV escaping and formula injection mitigation (`AC-CR004.3`).
     - Exclusion of waitlisted registrations.
     - API endpoint verification (`AC-CR004.4`).

### Verification Results
- **Pytest**: `66 passed in 0.49s` (full test suite including all previous CRs and new CR-004 tests).
- **Ruff Lint/Check**: `All checks passed!`