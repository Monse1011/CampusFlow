An implementation plan has been formulated for Change Request CR-004 (Registration CSV Export) based on the Product Owner's decisions and repository specifications.

---

# Implementation Plan — CR-004: Registration CSV Export

## 1. Scope & Objectives
Implement CSV export of active event registrations via service layer (`CampusFlowService.export_registrations_csv`) and API endpoint (`GET /events/{event_id}/registrations/export`), adhering strictly to:
1. **Event Existence Validation**: Unknown events raise `EventNotFoundError` (mapped to HTTP `404`).
2. **Authorization**: Only the event owner or an `ADMIN` can export registrations (checked via `actor_id` and `actor_role`). Unauthorized actors raise `AuthorizationError` (mapped to HTTP `403`). Missing or empty `actor_id` raises `AuthorizationError`.
3. **Active Registrations Only**: Exclude `WAITLISTED` or cancelled registrations.
4. **Strict Columns**: Header (`event_id,user_id`) plus one row per active registration. No secrets or unrelated user data.
5. **Robust CSV formatting & Injection mitigation**: Use `csv.writer` and `io.StringIO`, correctly escaping commas, quotes, and newlines, and prefixing field values starting with formula injection characters (`=`, `+`, `-`, `@`) with a single quote (`'`).
6. **Empty Active Registrations**: Return header only.
7. **Automated Tests**: Comprehensive unit and API tests covering all acceptance criteria and edge cases.

---

## 2. Requirements & Acceptance Criteria Mapping
- **AC-CR004.1 / PO spec (Event not found -> 404)**: Unknown event or event ID results in `EventNotFoundError` raised by service and caught as `404` in the API.
- **AC-CR004.2 / PO spec (Header + active registrations, strict columns `event_id,user_id`)**: Output contains header row `event_id,user_id` followed by data rows for all `ACTIVE` registrations. If no active registrations exist, output is header only.
- **AC-CR004.3 / PO spec (CSV escaping & Formula injection mitigation)**: Fields are properly escaped using `csv.writer` / `io.StringIO`, and formula injection characters (`=`, `+`, `-`, `@`) are prefixed with `'`.
- **AC-CR004.4 / PO spec (Automated tests & API endpoint)**: `GET /events/{event_id}/registrations/export` with media type `text/csv` and automated test suite in `tests/product/test_cr_004_csv_export.py`.
- **Non-functional constraint**: No secrets or unrelated user data included.

---

## 3. Proposed Changes & Task Breakdown

### TASK-01: Repository & Service Layer Methods for CSV Export
- **Files**:
  - `campusflow/repository.py`
  - `campusflow/service.py`
- **Changes**:
  - In `SQLiteCampusFlowRepository`, add `list_active_registrations(self, event_id: int) -> list[Registration]`: queries `SELECT event_id, user_id, status FROM registrations WHERE event_id = ? AND status = 'ACTIVE' ORDER BY id`.
  - In `CampusFlowService`, add `export_registrations_csv(self, event_id: int, actor_id: str | None, actor_role: str = "STUDENT") -> str`:
    1. Check event existence (raise `EventNotFoundError` if missing).
    2. Validate authentication/authorization (`actor_id` required, allow only if `actor_id == event.owner_id` or `actor_role.upper() == "ADMIN"`, else raise `AuthorizationError`).
    3. Fetch active registrations via repository method.
    4. Generate CSV using `io.StringIO` and `csv.writer`:
       - Header: `["event_id", "user_id"]`.
       - For each active registration, sanitize `event_id` and `user_id` against CSV formula injection (`=`, `+`, `-`, `@` prefixed with `'` if string or converted representation starts with one of those chars).
       - Write header and rows, return CSV string content.

### TASK-02: API Endpoint Integration (`GET /events/{event_id}/registrations/export`)
- **Files**:
  - `campusflow/api.py`
- **Changes**:
  - Add `@app.get("/events/{event_id}/registrations/export", response_class=PlainTextResponse)` (or `Response(content=..., media_type="text/csv")`).
  - Accept headers: `x_user_id: str | None = Header(default=None)`, `x_user_role: str = Header(default="STUDENT")`.
  - Call `service.export_registrations_csv(event_id, x_user_id, x_user_role)`.
  - Catch exceptions and map:
    - `EventNotFoundError` -> `HTTPException(404)`
    - `AuthorizationError` -> `HTTPException(403)`
    - `CampusFlowError` -> `HTTPException(400)`
  - Return `Response(content=csv_data, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=event_{event_id}_registrations.csv"})`.

### TASK-03: Automated Test Suite (`tests/product/test_cr_004_csv_export.py`)
- **Files**:
  - `tests/product/test_cr_004_csv_export.py`
- **Tests to include**:
  1. `test_export_csv_success_owner`: Owner successfully exports active registrations (header + rows).
  2. `test_export_csv_success_admin`: Admin successfully exports active registrations.
  3. `test_export_csv_unknown_event`: Requesting export for non-existent event raises `EventNotFoundError` (404 in API).
  4. `test_export_csv_unauthorized`: Non-owner student receives `AuthorizationError` (403 in API).
  5. `test_export_csv_no_active_registrations`: Event with 0 active registrations returns header only (`event_id,user_id\n`).
  6. `test_export_csv_escapes_and_formula_injection`: Verify CSV escaping of commas/quotes/newlines and formula injection mitigation (`=`, `+`, `-`, `@`).
  7. `test_export_csv_excludes_waitlisted`: Verify `WAITLISTED` registrations are not included in the export.

---

## 4. Architecture Constraints & Security Considerations
- **No Secrets / Unrelated Data**: Only `event_id` and `user_id` columns are included. Passwords, tokens, emails, or personal user data are excluded.
- **Authorization**: Strict check on event ownership (`event.owner_id`) or admin role (`ADMIN`), matching CR-002 authorization patterns.
- **CSV Injection Prevention**: Any field value starting with `=`, `+`, `-`, or `@` is prefixed with `'` to prevent spreadsheet formula execution vulnerabilities.
- **Proper HTTP Status Codes**: `404` for unknown events/registrations, `403` for authorization failures, `200` with `text/csv` media type on success.

---

## 5. Verification Commands
- `pytest tests/product/test_cr_004_csv_export.py`
- `pytest` (full test suite to ensure no regression across CR-001, CR-002, CR-003, and baseline tests)