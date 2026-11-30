# Implementation Plan — Change Request CR-003: Duplicate Registration Bug

## 1. Scope
CR-003 prevents duplicate user registrations for the same event (whether the existing registration is `ACTIVE` or `WAITLISTED`).
Specifically, according to the Product Owner decision:
1. **Repository/Database**: Add a `UNIQUE (event_id, user_id)` constraint/index in SQLite (`campusflow/repository.py`) so database-level integrity is guaranteed.
2. **Errors / Domain Exceptions**: Introduce a clear custom exception in `campusflow/errors.py` (e.g., `AlreadyRegisteredError` inheriting from `CampusFlowError`).
3. **Service Layer (`campusflow/service.py`)**: Check existing registration (`has_registration` or catching/checking prior to insertion) and raise `AlreadyRegisteredError` clearly if the user is already registered (`ACTIVE` or `WAITLISTED`). Ensure that duplicate registration attempts do not consume event capacity or add duplicate rows.
4. **API Layer (`campusflow/api.py`)**: Map `AlreadyRegisteredError` to an HTTP `409 Conflict` status code (or handle appropriately as requested: "409 Conflict en API").
5. **Product Tests (`tests/product/test_known_gaps.py`)**: Convert `tests/product/test_known_gaps.py` from `pytest.mark.xfail` to a passing regression test (`AC-CR003.4`), asserting that:
   - First registration succeeds.
   - Duplicate registration raises `AlreadyRegisteredError` (and HTTP 409 at API level).
   - Different users can still register without interference (`AC-CR003.3`).
   - Duplicate attempt does not consume capacity or modify active counts.

---

## 2. Requirements & Acceptance Criteria Mapping
- **AC-CR003.1**: First registration succeeds. -> Satisfied by TASK-01, TASK-03.
- **AC-CR003.2**: Duplicate registration is rejected clearly (raising `AlreadyRegisteredError` / 409 Conflict). -> Satisfied by TASK-01, TASK-02, TASK-03.
- **AC-CR003.3**: Different users can still register. -> Satisfied by TASK-03.
- **AC-CR003.4**: Regression test demonstrates the defect is fixed (`tests/product/test_known_gaps.py` passing). -> Satisfied by TASK-03.

---

## 3. Likely Files to Modify / Create
- `campusflow/errors.py`: Add `AlreadyRegisteredError`.
- `campusflow/repository.py`: Add `UNIQUE (event_id, user_id)` constraint in table schema (`_create_schema`).
- `campusflow/service.py`: Update `register()` to check if the user is already registered (or handle database constraint violation / check repository) and raise `AlreadyRegisteredError`.
- `campusflow/api.py`: Catch `AlreadyRegisteredError` and return `HTTPException(status_code=409, detail=str(exc))`.
- `tests/product/test_known_gaps.py`: Remove `@pytest.mark.xfail` and update/expand tests to thoroughly test duplicate rejection (both `ACTIVE` and `WAITLISTED`), capacity preservation, and multi-user registration.

---

## 4. Tasks and Task-to-AC Mapping

### TASK-01: Errors, Database Constraint, and Repository Support
- **Files**: `campusflow/errors.py`, `campusflow/repository.py`
- **Actions**:
  - Define `AlreadyRegisteredError(CampusFlowError)` in `campusflow/errors.py`.
  - Add `UNIQUE (event_id, user_id)` in the `registrations` table definition in `SQLiteCampusFlowRepository._create_schema()`.
- **AC Covered**: AC-CR003.2

### TASK-02: Service Logic and API Exception Mapping
- **Files**: `campusflow/service.py`, `campusflow/api.py`
- **Actions**:
  - In `CampusFlowService.register(event_id, user_id)`, check if `self.repository.has_registration(event_id, user_id)` (or handle sqlite integrity error), and raise `AlreadyRegisteredError(f"user {user_id!r} is already registered for event {event_id}")`.
  - In `campusflow/api.py`, import `AlreadyRegisteredError` and catch it in `register()`, raising `HTTPException(status_code=409, detail=str(exc))`.
- **AC Covered**: AC-CR003.1, AC-CR003.2, AC-CR003.3

### TASK-03: Regression Tests (`tests/product/test_known_gaps.py`)
- **Files**: `tests/product/test_known_gaps.py`
- **Actions**:
  - Remove `@pytest.mark.xfail` from `test_duplicate_registration_is_rejected`.
  - Verify that:
    1. First registration succeeds.
    2. Subsequent duplicate registration (when ACTIVE) raises `AlreadyRegisteredError`.
    3. Duplicate registration when WAITLISTED also raises `AlreadyRegisteredError`.
    4. Capacity / active counts are not affected by duplicate attempts.
    5. Different users (`student-1`, `student-2`) can successfully register for the same event.
  - Also add API test coverage if appropriate or ensure service tests cover all aspects.
- **AC Covered**: AC-CR003.1, AC-CR003.2, AC-CR003.3, AC-CR003.4

---

## 5. Verification Commands
- Run pytest on product tests:
  ```bash
  pytest tests/product/
  ```
- Run full pytest suite:
  ```bash
  pytest
  ```

---

## 6. Architecture Constraints & Security Considerations
- **No breaking changes**: Existing endpoints and functionality must remain intact.
- **SQLite Integrity**: `UNIQUE(event_id, user_id)` ensures data consistency at the database level.
- **HTTP 409 Conflict**: Appropriate semantic HTTP response for resource conflict (duplicate registration).

---

## 7. Assumptions & Open Questions
- Assumptions: The requirement specifies `AlreadyRegisteredError` in Service and `409 Conflict` in API, plus SQLite unique constraint. All requirements are fully specified by the Product Owner decision.