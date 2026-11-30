# Implementation Plan — CR-002: Event Modification Authorization

## 1. Scope & Objectives
Implement authorization rules for event modifications in CampusFlow, ensuring that:
1. Only the event owner or an administrator may modify an event.
2. Authorization and business logic validations are strictly enforced at the **Service layer** (`CampusFlowService.update_event`), adhering to NFR-01 (`API -> Service -> Repository`).
3. The server/service never trusts `owner_id` provided by the client (uses the `owner_id` stored in the database for the event).
4. Clear authorization failure (`AuthorizationError`, mapped to HTTP `403 Forbidden` in the API) is thrown if unauthorized or if authentication details are missing/invalid, without performing any partial modifications.
5. Validation rules on modification: `title` must not be empty, `capacity` must be greater than zero and greater than or equal to active registrations (`count_active_registrations(event_id)`).
6. API endpoint `PATCH /events/{event_id}` exposed with authentication headers/parameters (`X-User-Id` and `X-User-Role`, with defaults or fallback).
7. Comprehensive automated tests covering all acceptance criteria and edge cases.

---

## 2. Requirements & Acceptance Criteria Mapping
- **AC-CR002.1**: Owner can modify own event (`update_event` succeeds when `actor_id == event.owner_id`).
- **AC-CR002.2**: Administrator can modify any event (`update_event` succeeds when `actor_role.upper() == 'ADMIN'`, regardless of owner).
- **AC-CR002.3**: Another normal user receives clear authorization failure (`AuthorizationError` / HTTP 403 when `actor_id != event.owner_id` and role is not `ADMIN`).
- **AC-CR002.4**: Authorization is enforced in Service, not only API (logic resides in `CampusFlowService.update_event`).
- **NFR-01**: Business rules live in Service. Dependency direction: `API -> Service -> Repository`.
- **NFR-02**: Business-rule changes require automated tests.

---

## 3. Proposed Changes & Task Breakdown

### TASK-01: Add `AuthorizationError` and Repository update support
- **Files**:
  - `campusflow/errors.py`: Add `AuthorizationError(CampusFlowError)`.
  - `campusflow/repository.py`: Add `update_event(event_id: int, title: str, capacity: int) -> Event | None` method to update the event in SQLite.
- **ACs Satisfied**: AC-CR002.1, AC-CR002.2, AC-CR002.3, AC-CR002.4.

### TASK-02: Implement Service Layer Authorization and Validation (`update_event`)
- **Files**:
  - `campusflow/service.py`: Add `update_event(self, event_id: int, title: str, capacity: int, actor_id: str, actor_role: str = "STUDENT")`.
    - **Logic**:
      1. Check if event exists (`EventNotFoundError` if `None`).
      2. Check authentication/actor: if not `actor_id` or `actor_id.strip() == ""`, raise `AuthorizationError("actor_id is required")`.
      3. Check authorization: allow only if `actor_id == event.owner_id` or `actor_role.upper() == "ADMIN"`. Otherwise, raise `AuthorizationError(...)` (no partial modification).
      4. Validate business rules: `title` not empty (`InvalidEventError`), `capacity > 0` (`InvalidEventError`), and `capacity >= self.repository.count_active_registrations(event_id)` (`InvalidEventError` if capacity is less than current active registrations).
      5. Perform update via repository and return updated event.
- **ACs Satisfied**: AC-CR002.1, AC-CR002.2, AC-CR002.3, AC-CR002.4, NFR-01.

### TASK-03: Expose API Endpoint `PATCH /events/{event_id}`
- **Files**:
  - `campusflow/api.py`:
    - Add Pydantic model `EventUpdate(BaseModel)` with `title: str`, `capacity: int = Field(gt=0)`.
    - Add `PATCH /events/{event_id}` route accepting headers `X-User-Id: str` (or default/optional) and `X-User-Role: str = "STUDENT"` (or equivalent parameters/headers).
    - Handle exceptions: catch `EventNotFoundError` (404), `AuthorizationError` (403), `InvalidEventError` (400), and `CampusFlowError` (400).
- **ACs Satisfied**: AC-CR002.1, AC-CR002.2, AC-CR002.3, AC-CR002.4, NFR-01.

### TASK-04: Add Comprehensive Automated Tests
- **Files**:
  - `tests/product/test_service.py` & new tests in `tests/product/test_cr_002_authorization.py` (or extending existing test suites):
    - Test owner modifies own event successfully.
    - Test admin modifies another user's event successfully.
    - Test normal user trying to modify another user's event raises `AuthorizationError` (403).
    - Test unauthenticated or empty actor_id raises `AuthorizationError`.
    - Test validation failures (empty title, capacity <= 0, capacity less than active registrations).
    - Test API endpoint behavior (status codes 200, 403, 404, 400).
- **ACs Satisfied**: AC-CR002.1, AC-CR002.2, AC-CR002.3, AC-CR002.4, NFR-02.

---

## 4. Architecture Constraints & Security Considerations
- **Architecture**: `API -> Service -> Repository`. API handles HTTP translation and headers (`X-User-Id`, `X-User-Role`), delegating authorization and validation entirely to `CampusFlowService`.
- **Security**:
  - Never trust client-supplied owner ID for authorization checks (lookup `event.owner_id` from database).
  - Enforce explicit role check (`actor_role.upper() == 'ADMIN'`) and owner check (`actor_id == event.owner_id`).
  - Return clear authorization failure (`AuthorizationError` -> 403 Forbidden) without leaking sensitive internals or performing partial state updates.

---

## 5. Verification Commands
```bash
pytest
```
(and specific product tests via `pytest tests/product/`)

---

## 6. Assumptions & Open Questions
- **Assumption**: Headers `X-User-Id` and `X-User-Role` (with default role `"STUDENT"` if omitted) satisfy the API actor identification requirement.
- **Assumption**: `PATCH /events/{event_id}` is the designated HTTP method for event updates.