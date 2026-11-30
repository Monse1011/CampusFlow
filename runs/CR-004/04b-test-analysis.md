The implementation of **CR-004 (Registration CSV Export)** has been verified.

### Summary of Testing and Verification
- **Test Suite**: Existing tests in `tests/product/test_cr_004_csv_export.py` cover core functional requirements (AC-CR004.1 to AC-CR004.4).
- **Gap Analysis & Coverage**: Identified potential gaps regarding edge cases for `actor_id` validation and registration status filtering.
- **Test Addition**: Added `tests/product/test_cr_004_gaps.py` which includes:
    - Verification that missing or whitespace `actor_id` correctly raises authorization errors.
    - Verification that missing required headers in the API endpoint lead to expected failure status codes.
    - Verification that cancelled registrations are correctly excluded from the CSV output.
- **Verification Result**:
    - All tests passed (`69 passed`).
    - Linting passed (`ruff check` returned clean).

The implementation and test coverage satisfy the requirements for CR-004. No further test gaps identified.