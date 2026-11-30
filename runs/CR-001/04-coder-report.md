I have successfully implemented **CR-001: Event Waitlist** according to the approved plan, architecture rules, and acceptance criteria.

### Summary of Changes

1. **TASK-01: Domain & Repository Updates (`campusflow/domain.py`, `campusflow/repository.py`)**
   - Added `status` (`ACTIVE` / `WAITLISTED`, defaulting to `ACTIVE`) to the `Registration` dataclass and database schema.
   - Implemented repository methods: `count_active_registrations`, `get_registration`, `get_next_waitlisted_user`, and `update_registration_status`.

2. **TASK-02 & TASK-03: Service Logic (`campusflow/service.py`)**
   - Updated `register()` to mark registrations as `ACTIVE` when below capacity and `WAITLISTED` when capacity is reached (removing `CapacityReachedError`).
   - Updated `cancel()` to check registration status upon cancellation and automatically promote the oldest `WAITLISTED` user (FIFO order via table primary key `id`) to `ACTIVE` when an `ACTIVE` participant cancels.

3. **TASK-04: API Alignment (`campusflow/api.py`)**
   - Removed the `CapacityReachedError` exception handler in favor of returning `201 Created` with the waitlist status body.

4. **TASK-05: Testing (`tests/product/test_service.py`)**
   - Updated existing tests and added comprehensive test cases covering full-capacity waitlisting, FIFO promotion order, and waitlist cancellation behavior.

### Verification Results
- **Pytest**: `43 passed, 1 xfailed`
- **Ruff Lint/Check**: `All checks passed!`