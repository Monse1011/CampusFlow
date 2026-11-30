The provided code and test changes implement the requested Event Waitlist functionality. I have reviewed the diffs across `api.py`, `domain.py`, `repository.py`, `service.py`, and the updated tests in `tests/product/test_service.py`.

### Findings

1.  **Requirement Alignment:** The changes correctly implement the "WAITLISTED" status instead of throwing `CapacityReachedError`. The promotion logic upon cancellation of an "ACTIVE" participant is present. The FIFO behavior is ensured by `ORDER BY id ASC` in `repository.py`.
2.  **API Consistency:** The `api.py` changes correctly remove the 409 error handling, leaving the registration logic to return a `201` with the object (implicitly, as the service no longer raises `CapacityReachedError`).
3.  **Data Model:** The addition of `status` to `Registration` and the database schema update in `SQLiteCampusFlowRepository` are handled consistently.
4.  **Test Coverage:** The new tests in `tests/product/test_service.py` cover:
    *   `test_registration_waitlists_when_event_is_full` (AC-CR001.2)
    *   `test_cancel_active_registration_promotes_first_waitlisted` (AC-CR001.4)
    *   `test_waitlist_fifo_promotion_order` (AC-CR001.3)
    *   `test_cancel_waitlisted_user_does_not_promote_others` (Business Rule 2)
    *   Existing tests ensure backward compatibility (AC-CR001.5)

### Verification
The provided verification log shows all tests passed (`44 passed`), which includes the new test scenarios. The code follows the existing patterns in the repository.

REVIEW_STATUS: PASS