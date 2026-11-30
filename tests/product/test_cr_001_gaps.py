import pytest

from campusflow.errors import RegistrationNotFoundError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def service():
    return CampusFlowService(SQLiteCampusFlowRepository())


def test_cr001_gaps_multiple_promotions_and_edge_cases(service):
    """Test additional edge cases for CR-001:
    1. Cancelling an active registration when multiple users are
       waitlisted promotes only the first (FIFO).
    2. Cancelling multiple active participants sequentially promotes
       waitlisted users in correct FIFO order.
    3. Cancelling a non-existent registration raises RegistrationNotFoundError.
    4. Registering for an event with capacity > 1 fills up to capacity
       as ACTIVE, then subsequent users as WAITLISTED.
    """
    event = service.create_event("Multi-capacity Event", 2, "owner-1")

    r1 = service.register(event.id, "u1")
    r2 = service.register(event.id, "u2")
    r3 = service.register(event.id, "u3")
    r4 = service.register(event.id, "u4")

    assert r1.status == "ACTIVE"
    assert r2.status == "ACTIVE"
    assert r3.status == "WAITLISTED"
    assert r4.status == "WAITLISTED"

    service.cancel(event.id, "u1")
    assert service.repository.get_registration(event.id, "u3").status == "ACTIVE"
    assert service.repository.get_registration(event.id, "u4").status == "WAITLISTED"

    service.cancel(event.id, "u2")
    assert service.repository.get_registration(event.id, "u4").status == "ACTIVE"

    with pytest.raises(RegistrationNotFoundError):
        service.cancel(event.id, "non-existent")
