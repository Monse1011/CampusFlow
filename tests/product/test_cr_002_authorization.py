import pytest
from fastapi.testclient import TestClient

from campusflow.api import app
from campusflow.errors import AuthorizationError, EventNotFoundError, InvalidEventError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def service():
    return CampusFlowService(SQLiteCampusFlowRepository())


@pytest.fixture
def client():
    return TestClient(app)


def test_owner_can_modify_own_event(service):
    event = service.create_event("Original Title", 10, "owner-1")
    updated = service.update_event(
        event.id, "Updated Title", 15, actor_id="owner-1", actor_role="STUDENT"
    )
    assert updated.title == "Updated Title"
    assert updated.capacity == 15
    assert updated.owner_id == "owner-1"


def test_administrator_can_modify_any_event(service):
    event = service.create_event("Original Title", 10, "owner-1")
    updated = service.update_event(
        event.id, "Admin Modified", 20, actor_id="admin-99", actor_role="ADMIN"
    )
    assert updated.title == "Admin Modified"
    assert updated.capacity == 20


def test_normal_user_receives_authorization_failure_when_modifying_others_event(service):
    event = service.create_event("Original Title", 10, "owner-1")
    with pytest.raises(AuthorizationError):
        service.update_event(
            event.id, "Hacked Title", 50, actor_id="other-user", actor_role="STUDENT"
        )


def test_missing_or_empty_actor_id_raises_authorization_error(service):
    event = service.create_event("Original Title", 10, "owner-1")
    with pytest.raises(AuthorizationError):
        service.update_event(
            event.id, "New Title", 10, actor_id="", actor_role="STUDENT"
        )
    with pytest.raises(AuthorizationError):
        service.update_event(
            event.id, "New Title", 10, actor_id=None, actor_role="ADMIN"
        )


def test_update_event_validations(service):
    event = service.create_event("Original Title", 5, "owner-1")
    service.register(event.id, "student-1")
    service.register(event.id, "student-2")

    # Empty title
    with pytest.raises(InvalidEventError):
        service.update_event(event.id, "", 5, actor_id="owner-1")

    # Capacity zero or negative
    with pytest.raises(InvalidEventError):
        service.update_event(event.id, "Title", 0, actor_id="owner-1")

    # Capacity less than active registrations (2 active)
    with pytest.raises(InvalidEventError):
        service.update_event(event.id, "Title", 1, actor_id="owner-1")

    # Capacity equal or greater than active registrations succeeds
    updated = service.update_event(event.id, "Title", 2, actor_id="owner-1")
    assert updated.capacity == 2


def test_update_nonexistent_event_raises_not_found(service):
    with pytest.raises(EventNotFoundError):
        service.update_event(999, "Title", 10, actor_id="owner-1")


def test_api_patch_event_success_owner(client):
    res = client.post(
        "/events",
        json={"title": "Meetup", "capacity": 10, "owner_id": "alice"},
    )
    event_id = res.json()["id"]

    patch_res = client.patch(
        f"/events/{event_id}",
        json={"title": "Alice Meetup", "capacity": 12},
        headers={"X-User-Id": "alice", "X-User-Role": "STUDENT"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Alice Meetup"
    assert patch_res.json()["capacity"] == 12


def test_api_patch_event_success_admin(client):
    res = client.post(
        "/events",
        json={"title": "Meetup", "capacity": 10, "owner_id": "alice"},
    )
    event_id = res.json()["id"]

    patch_res = client.patch(
        f"/events/{event_id}",
        json={"title": "Admin Meetup", "capacity": 20},
        headers={"X-User-Id": "admin-guy", "X-User-Role": "ADMIN"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Admin Meetup"


def test_api_patch_event_forbidden_normal_user(client):
    res = client.post(
        "/events",
        json={"title": "Meetup", "capacity": 10, "owner_id": "alice"},
    )
    event_id = res.json()["id"]

    patch_res = client.patch(
        f"/events/{event_id}",
        json={"title": "Malicious Update", "capacity": 20},
        headers={"X-User-Id": "bob", "X-User-Role": "STUDENT"},
    )
    assert patch_res.status_code == 403


def test_api_patch_event_not_found(client):
    patch_res = client.patch(
        "/events/9999",
        json={"title": "Ghost", "capacity": 10},
        headers={"X-User-Id": "alice", "X-User-Role": "ADMIN"},
    )
    assert patch_res.status_code == 404
