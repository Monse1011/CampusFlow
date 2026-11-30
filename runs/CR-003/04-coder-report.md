I have successfully implemented Change Request **CR-003 (Duplicate Registration Bug)** according to the approved plan and requirements.

### Summary of Changes:
1. **`campusflow/errors.py` (TASK-01)**:
   - Introduced `AlreadyRegisteredError(CampusFlowError)`.
2. **`campusflow/repository.py` (TASK-01)**:
   - Added `UNIQUE (event_id, user_id)` constraint to the `registrations` table schema to ensure database-level uniqueness.
3. **`campusflow/service.py` & `campusflow/api.py` (TASK-02)**:
   - Updated `CampusFlowService.register()` to check for existing registrations and raise `AlreadyRegisteredError` when a user attempts to register more than once for the same event (whether active or waitlisted), ensuring capacity/counts are unaffected.
   - Updated FastAPI router in `campusflow/api.py` to map `AlreadyRegisteredError` to `HTTP 409 Conflict`.
4. **`tests/product/test_known_gaps.py` (TASK-03)**:
   - Removed `@pytest.mark.xfail` and expanded regression test coverage to verify AC-CR003.1 through AC-CR003.4 (first registration succeeds, duplicate registration rejected with `AlreadyRegisteredError`, waitlisted and active duplicates rejected, capacity preserved, and different users able to register).

---

### Verification Results:
- **`pytest`**: `47 passed, 0 failed` (regression test converted from xfail to passing).
- **`ruff check`**: All checks passed with zero lint errors.