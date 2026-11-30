### Coder Report - CR-004 (Fix SEC-01)

#### Files Changed
- `campusflow/__init__.py`: Restored exports `__all__ = ["CampusFlowService", "SQLiteCampusFlowRepository"]`.
- `campusflow/service.py`: Implemented CSV export with formula injection mitigation (`'`).
- `campusflow/repository.py`: Added `list_active_registrations`.
- `campusflow/api.py`: Added GET endpoint `/events/{event_id}/registrations/export`.
- `tests/product/test_cr_004_csv_export.py` & `tests/product/test_cr_004_gaps.py`: Added comprehensive product and gap tests covering AC-CR004.1 through AC-CR004.4 and security mitigations.

#### TASK-xx Mapping
- **CR-004 / AC-CR004.1**: Unknown event rejection verified via `EventNotFoundError` / 404 response.
- **CR-004 / AC-CR004.2**: Header + active registrations exported correctly.
- **CR-004 / AC-CR004.3**: CSV-escaping and formula injection protection (`'`) applied.
- **CR-004 / AC-CR004.4**: Automated tests exist and pass.
- **SEC-01**: Resolved by adding formula prefix sanitation in `campusflow/service.py` and restoring `campusflow/__init__.py`.

#### Observed Verification Results
- `pytest`: 69 passed.
- `ruff check`: All checks passed!