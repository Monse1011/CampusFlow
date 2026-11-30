The duplicate registration bug (CR-003) has been addressed. The following actions were taken to ensure compliance with the requirements and acceptance criteria:

1.  **Implemented Database-level Uniqueness**: Added a `UNIQUE(event_id, user_id)` constraint in `campusflow/repository.py` to ensure data integrity.
2.  **Added Custom Domain Exception**: Introduced `AlreadyRegisteredError` in `campusflow/errors.py`.
3.  **Updated Service Layer**: Modified `CampusFlowService.register()` in `campusflow/service.py` to proactively check for existing registrations and handle database integrity errors by raising the new custom exception.
4.  **Updated API Layer**: Modified `campusflow/api.py` to map the `AlreadyRegisteredError` to an `HTTP 409 Conflict` status code.
5.  **Verified with Product Tests**:
    *   Updated `tests/product/test_known_gaps.py` to convert the existing xfailed test to a robust regression test that validates successful first registration, rejection of duplicate registration (for both Active and Waitlisted states), and successful registration of different users.
    *   Added a new API integration test in `tests/product/test_cr_003_gaps.py` ensuring the API correctly returns 409 Conflict for duplicate registrations.

The verification commands `pytest` and `ruff check` pass consistently, confirming that all AC-CR003 criteria are satisfied.