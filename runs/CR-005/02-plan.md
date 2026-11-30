# Implementation Plan — Change Request CR-005: Priority Access

Organized by the Planner Agent based on the Product Owner's clarified decision (`Aclaracion de Product Owner (Slide 16): los usuarios con rol STAFF tienen prioridad unicamente dentro de la lista de espera. STAFF se promueve antes que STUDENT y se conserva orden FIFO dentro de cada grupo. La prioridad nunca desplaza usuarios ACTIVE y el rol proviene de estado confiable del servidor.`).

---

## 1. Scope
Implement priority access for `STAFF` users joining popular (full) events. Specifically:
1. **Waitlist Priority**: When an event is at capacity, new registrations are placed on the waitlist.
2. **Promotion Priority**: When an `ACTIVE` participant cancels, the next user promoted from the waitlist must prioritize `STAFF` users over `STUDENT` users.
3. **FIFO Within Groups**: Within each role group (`STAFF` vs `STUDENT`), users are promoted in First-In-First-Out (FIFO) order (i.e. oldest registration/waitlisted entry first).
4. **Active Protection**: Priority only affects the waitlist; `STAFF` waitlisted users never displace already `ACTIVE` participants upon registration or cancellation.
5. **Server-Trusted Source**: The user's role (`user_role`, default `"STUDENT"`, accepting `"STAFF"` or `"ADMIN"`) is provided via reliable server request/service context (headers `X-User-Role` in API and parameter in `Service.register(...)`).

---

## 2. Requirements & Acceptance Criteria

- **AC-CR005.1 (Staff Waitlist Promotion Priority)**: When promoting from the waitlist due to an `ACTIVE` cancellation, any `WAITLISTED` user with role `STAFF` is promoted before `WAITLISTED` users with role `STUDENT`.
- **AC-CR005.2 (FIFO Within Role Groups)**: Within `STAFF` waitlisted users, promotion follows FIFO (oldest ID first). Within `STUDENT` waitlisted users, promotion also follows FIFO (oldest ID first).
- **AC-CR005.3 (Active Status Inviolability)**: Priority applies strictly within the waitlist; existing `ACTIVE` registrations are never displaced or demoted when a `STAFF` user registers or when promotions occur.
- **AC-CR005.4 (Server-Trusted Role Context)**: The user role (`STAFF`, `STUDENT`, etc.) is passed securely through the API layer (`X-User-Role` header) and Service layer method parameters (`user_role: str = "STUDENT"`).

---

## 3. Likely Repository & Domain Files
- `campusflow/domain.py` (Ensure `Registration` / data structures handle or carry user role information if necessary, or pass role appropriately in service/repository).
- `campusflow/repository.py` (Update `get_next_waitlisted_user(event_id)` or add query ordering by role priority `STAFF` before `STUDENT`, then `id ASC`).
- `campusflow/service.py` (Update `register` and `cancel` to accept/pass `user_role`).
- `campusflow/api.py` (Update `POST /events/{event_id}/registrations` to accept `X-User-Role` header, passing it to `service.register`).
- `docs/REQUIREMENTS.md` & `docs/SPEC.md` (Document CR-005 requirements and specs).

---

## 4. Proposed Tasks

| Task ID | Description | Acceptance Criteria Satisfied |
| :--- | :--- | :--- |
| **TASK-01** | **Domain & Repository Support**: Update registration data model and SQLite schema / queries so that `get_next_waitlisted_user(event_id)` queries the oldest `WAITLISTED` user prioritizing `STAFF` over `STUDENT` (with FIFO `id ASC` tie-breaking within each group). Ensure registration persistence stores user role (or queries role from a reliable source/table if stored). *Self-contained note: check if `registrations` table needs `user_role` column or if `User` / registration record tracks role.* | AC-CR005.1, AC-CR005.2 |
| **TASK-02** | **Service Layer Integration**: Update `CampusFlowService.register` and `CampusFlowService.cancel` to accept `user_role` (default `"STUDENT"`), store role in registration if not already stored, and invoke the priority-aware waitlist promotion query on cancellation. | AC-CR005.1, AC-CR005.3, AC-CR005.4 |
| **TASK-03** | **API Layer Integration**: Update `POST /events/{event_id}/registrations` in `campusflow/api.py` to accept `X-User-Role` header (default `"STUDENT"`), passing it to the service layer. | AC-CR005.4 |
| **TASK-04** | **Documentation & Testing**: Add comprehensive test cases in `tests/product/test_service.py` (and API tests) covering: (a) `STAFF` waitlist promotion precedence over `STUDENT`, (b) FIFO order within `STAFF` and `STUDENT` groups, (c) active participants remaining unaffected, and (d) `X-User-Role` header integration. Update `docs/REQUIREMENTS.md` and `docs/SPEC.md`. | AC-CR005.1, AC-CR005.2, AC-CR005.3, AC-CR005.4 |

---

## 5. Architecture Constraints & Security Considerations
- **Architecture**: Strict dependency direction `API -> Service -> Repository`. Business logic (priority ordering rules) resides entirely in the Service and Repository layers.
- **Security**: Roles are derived exclusively from trusted server context (`X-User-Role` header or service parameters), preventing client-side privilege escalation without server validation.

---

## 6. Verification Commands
- Run pytest suite:
  ```bash
  pytest
  ```
- Run product service tests specifically:
  ```bash
  pytest tests/product/test_service.py
  ```

---

## 7. Assumptions & Open Questions
- **Assumption**: The `registrations` table can store `user_role` (or user role is provided during registration). We will add a `user_role` column to `registrations` (defaulting to `'STUDENT'`) so that waitlisted user roles are persisted correctly across cancellation and promotion cycles.