from .errors import (
    AlreadyRegisteredError,
    EventNotFoundError,
    InvalidEventError,
    RegistrationNotFoundError,
)
from .repository import SQLiteCampusFlowRepository


class CampusFlowService:
    def __init__(self, repository: SQLiteCampusFlowRepository) -> None:
        self.repository = repository

    def create_event(self, title: str, capacity: int, owner_id: str):
        if not title.strip():
            raise InvalidEventError("title is required")
        if capacity <= 0:
            raise InvalidEventError("capacity must be greater than zero")
        if not owner_id.strip():
            raise InvalidEventError("owner_id is required")
        return self.repository.create_event(title.strip(), capacity, owner_id.strip())

    def list_events(self):
        return self.repository.list_events()

    def register(self, event_id: int, user_id: str):
        event = self.repository.get_event(event_id)
        if event is None:
            raise EventNotFoundError(f"event {event_id} not found")
        
        if self.repository.has_registration(event_id, user_id):
            raise AlreadyRegisteredError(
                f"user {user_id!r} is already registered for event {event_id}"
            )
        
        active_count = self.repository.count_active_registrations(event_id)
        status = "ACTIVE" if active_count < event.capacity else "WAITLISTED"
        
        try:
            return self.repository.add_registration(event_id, user_id, status)
        except Exception as exc:
            if self.repository.has_registration(event_id, user_id):
                raise AlreadyRegisteredError(
                    f"user {user_id!r} is already registered for event {event_id}"
                ) from exc
            raise

    def cancel(self, event_id: int, user_id: str) -> None:
        if self.repository.get_event(event_id) is None:
            raise EventNotFoundError(f"event {event_id} not found")
        
        registration = self.repository.get_registration(event_id, user_id)
        if registration is None:
            raise RegistrationNotFoundError(
                f"user {user_id!r} is not registered for event {event_id}"
            )
        
        self.repository.remove_registration(event_id, user_id)

        if registration.status == "ACTIVE":
            next_waitlisted = self.repository.get_next_waitlisted_user(event_id)
            if next_waitlisted is not None:
                self.repository.update_registration_status(
                    event_id, next_waitlisted.user_id, "ACTIVE"
                )
