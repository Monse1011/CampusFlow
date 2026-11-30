import pytest
from fastapi.testclient import TestClient

from campusflow.api import app
from campusflow.repository import SQLiteCampusFlowRepository
from campusflow.service import CampusFlowService


@pytest.fixture
def repo(tmp_path):
    db_file = tmp_path / "test_gaps_cr004.db"
    return SQLiteCampusFlowRepository(db_file)


@pytest.fixture
def service(repo):
    return CampusFlowService(repo)


@pytest.fixture
def client():
    return TestClient(app)


def test_export_csv_missing_actor_id_raises_authorization_error(service):
    event = service.create_event("Workshop", 10, "owner-1")
    service.register(event.id, "user-alice")

    with pytest.raises(Exception) as exc_info:
        service.export_registrations_csv(event.id, None, "STUDENT")
    assert "actor_id" in str(exc_info.value).lower()

    with pytest.raises(Exception) as exc_info2:
        service.export_registrations_csv(event.id, "   ", "STUDENT")
    assert "actor_id" in str(exc_info2.value).lower()


def test_api_export_csv_missing_headers(client):
    res = client.post(
        "/events",
        json={"title": "API Workshop", "capacity": 5, "owner_id": "owner-1"},
    )
    event_id = res.json()["id"]

    # Missing x-user-id header should result in 403 or 400 (authorization failure)
    resp = client.get(f"/events/{event_id}/registrations/export")
    assert resp.status_code in (401, 403, 422)


def test_export_csv_cancelled_registrations_excluded(service):
    event = service.create_event("Workshop", 10, "owner-1")
    service.register(event.id, "user-active")
    service.register(event.id, "user-cancelled")
    service.cancel(event.id, "user-cancelled")

    csv_data = service.export_registrations_csv(event.id, "owner-1", "STUDENT")
    lines = csv_data.strip().splitlines()

    assert len(lines) == 2
    assert f"{event.id},user-active" in lines
    assert "user-cancelled" not in csv_data
