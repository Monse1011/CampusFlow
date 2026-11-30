import pytest
from fastapi.testclient import TestClient

from campusflow.api import app
from campusflow.errors import AuthorizationError, EventNotFoundError
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def repo(tmp_path):
    db_file = tmp_path / "test.db"
    return SQLiteCampusFlowRepository(db_file)


@pytest.fixture
def service(repo):
    return CampusFlowService(repo)


@pytest.fixture
def client():
    return TestClient(app)


def test_export_csv_success_owner(service):
    event = service.create_event("Workshop", 10, "owner-1")
    service.register(event.id, "user-alice")
    service.register(event.id, "user-bob")

    csv_data = service.export_registrations_csv(event.id, "owner-1", "STUDENT")
    lines = csv_data.strip().splitlines()

    assert lines[0] == "event_id,user_id"
    assert f"{event.id},user-alice" in lines
    assert f"{event.id},user-bob" in lines
    assert len(lines) == 3


def test_export_csv_success_admin(service):
    event = service.create_event("Workshop", 10, "owner-1")
    service.register(event.id, "user-alice")

    csv_data = service.export_registrations_csv(event.id, "admin-user", "ADMIN")
    lines = csv_data.strip().splitlines()

    assert lines[0] == "event_id,user_id"
    assert lines[1] == f"{event.id},user-alice"


def test_export_csv_unknown_event(service):
    with pytest.raises(EventNotFoundError):
        service.export_registrations_csv(999, "owner-1", "STUDENT")


def test_export_csv_unauthorized(service):
    event = service.create_event("Workshop", 10, "owner-1")
    service.register(event.id, "user-alice")

    with pytest.raises(AuthorizationError):
        service.export_registrations_csv(event.id, "other-user", "STUDENT")


def test_export_csv_no_active_registrations(service):
    event = service.create_event("Workshop", 10, "owner-1")
    csv_data = service.export_registrations_csv(event.id, "owner-1", "STUDENT")
    lines = csv_data.strip().splitlines()

    assert len(lines) == 1
    assert lines[0] == "event_id,user_id"


def test_export_csv_escapes_and_formula_injection(service):
    event = service.create_event("Workshop", 10, "owner-1")
    # Formula injection user IDs and special chars
    service.register(event.id, "=SUM(1,1)")
    service.register(event.id, "+cmd|' /C calc'")
    service.register(event.id, "-1+1")
    service.register(event.id, "@SUM(A1:A2)")
    service.register(event.id, "normal,user\"with\nnewlines")

    csv_data = service.export_registrations_csv(event.id, "owner-1", "STUDENT")

    assert "'=SUM(1,1)" in csv_data
    assert "'+cmd|' /C calc'" in csv_data
    assert "'-1+1" in csv_data
    assert "'@SUM(A1:A2)" in csv_data
    assert '"normal,user""with\nnewlines"' in csv_data


def test_export_csv_excludes_waitlisted(service):
    event = service.create_event("Workshop", 1, "owner-1")
    service.register(event.id, "user-active")
    service.register(event.id, "user-waitlisted")

    csv_data = service.export_registrations_csv(event.id, "owner-1", "STUDENT")
    lines = csv_data.strip().splitlines()

    assert len(lines) == 2
    assert f"{event.id},user-active" in lines
    assert "user-waitlisted" not in csv_data


def test_api_export_registrations_csv_endpoints(client):
    # Setup event & registrations via API/service
    res = client.post(
        "/events",
        json={"title": "API Workshop", "capacity": 5, "owner_id": "owner-1"},
    )
    event_id = res.json()["id"]

    client.post(f"/events/{event_id}/registrations", json={"user_id": "alice"})
    client.post(f"/events/{event_id}/registrations", json={"user_id": "bob"})

    # Success export as owner
    resp = client.get(
        f"/events/{event_id}/registrations/export",
        headers={"x-user-id": "owner-1", "x-user-role": "STUDENT"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert "event_id,user_id" in resp.text
    assert f"{event_id},alice" in resp.text
    assert f"{event_id},bob" in resp.text

    # Unauthorized export as non-owner student
    resp_unauth = client.get(
        f"/events/{event_id}/registrations/export",
        headers={"x-user-id": "intruder", "x-user-role": "STUDENT"},
    )
    assert resp_unauth.status_code == 403

    # Unknown event
    resp_404 = client.get(
        "/events/9999/registrations/export",
        headers={"x-user-id": "owner-1", "x-user-role": "STUDENT"},
    )
    assert resp_404.status_code == 404
