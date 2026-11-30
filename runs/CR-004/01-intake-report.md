# Intake Report: Change Request CR-004 (Registration CSV Export)

## 1. Requested Outcome
Allow organizers to export active event registrations as a CSV format via the API/service layer, validating event existence, returning header plus one row per active registration, properly escaping CSV fields, and avoiding secrets or unrelated user data while including automated tests.

## 2. Relevant Requirements & Acceptance Criteria
- **AC-CR004.1**: Unknown event is rejected.
- **AC-CR004.2**: Header + one row per active registration.
- **AC-CR004.3**: Fields are correctly CSV-escaped.
- **AC-CR004.4**: Automated tests exist.
- Non-functional constraint: Do not include secrets or unrelated user data.

## 3. Ambiguities & Conflicts
- No contradictions or ambiguities detected. Requirements and criteria are clear and testable.

## 4. Likely Repository Areas
- `campusflow/service.py` (Business logic for export / fetching active registrations / event validation)
- `campusflow/repository.py` (Querying active registrations for an event)
- `campusflow/api.py` (API endpoint for CSV export)
- `tests/product/` (Automated tests for CR-004)

RECOMMENDATION: PROCEED