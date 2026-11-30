import pytest

from campusflow.errors import AlreadyRegisteredError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


def test_duplicate_registration_is_rejected():
    service = CampusFlowService(SQLiteCampusFlowRepository())
    event = service.create_event("Popular Event", 1, "owner-1")
    
    # AC-CR003.1: First registration succeeds
    reg1 = service.register(event.id, "student-1")
    assert reg1.status == "ACTIVE"
    assert service.repository.count_active_registrations(event.id) == 1

    # AC-CR003.2: Duplicate registration is rejected clearly with AlreadyRegisteredError
    with pytest.raises(AlreadyRegisteredError):
        service.register(event.id, "student-1")

    # Verify duplicate attempt did not affect capacity or counts
    assert len(service.repository.list_registrations(event.id)) == 1
    assert service.repository.count_active_registrations(event.id) == 1

    # Also test duplicate rejection when waitlisted
    event2 = service.create_event("Waitlist Event", 1, "owner-1")
    service.register(event2.id, "student-1") # ACTIVE
    service.register(event2.id, "student-2") # WAITLISTED

    with pytest.raises(AlreadyRegisteredError):
        service.register(event2.id, "student-1")
    with pytest.raises(AlreadyRegisteredError):
        service.register(event2.id, "student-2")

    # AC-CR003.3: Different users can still register
    event3 = service.create_event("Multi User Event", 2, "owner-1")
    reg_a = service.register(event3.id, "student-1")
    reg_b = service.register(event3.id, "student-2")
    assert reg_a.status == "ACTIVE"
    assert reg_b.status == "ACTIVE"
    assert len(service.repository.list_registrations(event3.id)) == 2
