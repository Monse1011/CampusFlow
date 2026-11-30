import sqlite3

from fastapi.testclient import TestClient

from campusflow.api import app, service

# The default in-memory db uses thread-local access by default with standard sqlite3.
# For TestClient, we force check_same_thread=False by re-initializing.
service.repository.connection = sqlite3.connect(":memory:", check_same_thread=False)
service.repository.connection.row_factory = sqlite3.Row
service.repository._create_schema()

client = TestClient(app)


def test_api_duplicate_registration_returns_409():
    # Setup
    event_payload = {"title": "API Test Event", "capacity": 1, "owner_id": "owner-1"}
    event_response = client.post("/events", json=event_payload)
    event_id = event_response.json()["id"]

    # First registration (Success)
    resp1 = client.post(
        f"/events/{event_id}/registrations", json={"user_id": "student-api-1"}
    )
    assert resp1.status_code == 201

    # Duplicate registration (Conflict)
    resp2 = client.post(
        f"/events/{event_id}/registrations", json={"user_id": "student-api-1"}
    )
    assert resp2.status_code == 409
    assert "already registered" in resp2.json()["detail"].lower()
