from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field

from .errors import (
    AlreadyRegisteredError,
    AuthorizationError,
    CampusFlowError,
    EventNotFoundError,
    InvalidEventError,
    RegistrationNotFoundError,
)
from .repository import SQLiteCampusFlowRepository
from .service import CampusFlowService

app = FastAPI(title="CampusFlow", version="0.1.0")
repo = SQLiteCampusFlowRepository("campusflow.db")
service = CampusFlowService(repo)


class EventCreate(BaseModel):
    title: str
    capacity: int = Field(gt=0)
    owner_id: str


class EventUpdate(BaseModel):
    title: str
    capacity: int = Field(gt=0)


class RegistrationCreate(BaseModel):
    user_id: str


@app.get("/events")
def list_events():
    return service.list_events()


@app.post("/events", status_code=201)
def create_event(payload: EventCreate):
    return service.create_event(payload.title, payload.capacity, payload.owner_id)


@app.patch("/events/{event_id}")
def update_event(
    event_id: int,
    payload: EventUpdate,
    x_user_id: str | None = Header(default=None),
    x_user_role: str = Header(default="STUDENT"),
):
    try:
        return service.update_event(
            event_id, payload.title, payload.capacity, x_user_id, x_user_role
        )
    except EventNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AuthorizationError as exc:
        raise HTTPException(403, str(exc)) from exc
    except InvalidEventError as exc:
        raise HTTPException(400, str(exc)) from exc
    except CampusFlowError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/events/{event_id}/registrations", status_code=201)
def register(event_id: int, payload: RegistrationCreate):
    try:
        return service.register(event_id, payload.user_id)
    except EventNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AlreadyRegisteredError as exc:
        raise HTTPException(409, str(exc)) from exc
    except CampusFlowError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.delete("/events/{event_id}/registrations/{user_id}", status_code=204)
def cancel(event_id: int, user_id: str):
    try:
        service.cancel(event_id, user_id)
    except (EventNotFoundError, RegistrationNotFoundError) as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/events/{event_id}/registrations/export")
def export_registrations_csv(
    event_id: int,
    x_user_id: str | None = Header(default=None),
    x_user_role: str = Header(default="STUDENT"),
):
    try:
        csv_data = service.export_registrations_csv(event_id, x_user_id, x_user_role)
    except EventNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AuthorizationError as exc:
        raise HTTPException(403, str(exc)) from exc
    except CampusFlowError as exc:
        raise HTTPException(400, str(exc)) from exc

    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=event_{event_id}_registrations.csv"},
    )

