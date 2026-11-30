import csv
import io

from .errors import (
    AlreadyRegisteredError,
    AuthorizationError,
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

    def update_event(
        self,
        event_id: int,
        title: str,
        capacity: int,
        actor_id: str | None,
        actor_role: str = "STUDENT",
    ):
        event = self.repository.get_event(event_id)
        if event is None:
            raise EventNotFoundError(f"event {event_id} not found")

        if not actor_id or not actor_id.strip():
            raise AuthorizationError("actor_id is required for authorization")

        is_admin = actor_role and actor_role.strip().upper() == "ADMIN"
        is_owner = actor_id == event.owner_id

        if not (is_admin or is_owner):
            raise AuthorizationError(
                f"user {actor_id!r} is not authorized to modify event {event_id}"
            )

        if not title.strip():
            raise InvalidEventError("title is required")
        if capacity <= 0:
            raise InvalidEventError("capacity must be greater than zero")

        active_registrations = self.repository.count_active_registrations(event_id)
        if capacity < active_registrations:
            raise InvalidEventError(
                f"capacity cannot be less than active registrations ({active_registrations})"
            )

        updated = self.repository.update_event(event_id, title.strip(), capacity)
        if updated is None:
            raise EventNotFoundError(f"event {event_id} not found")
        return updated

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

    def export_registrations_csv(
        self,
        event_id: int,
        actor_id: str | None,
        actor_role: str = "STUDENT",
    ) -> str:
        event = self.repository.get_event(event_id)
        if event is None:
            raise EventNotFoundError(f"event {event_id} not found")

        if not actor_id or not actor_id.strip():
            raise AuthorizationError("actor_id is required for authorization")

        is_admin = actor_role and actor_role.strip().upper() == "ADMIN"
        is_owner = actor_id == event.owner_id

        if not (is_admin or is_owner):
            raise AuthorizationError(
                f"user {actor_id!r} is not authorized to export registrations for event {event_id}"
            )

        active_regs = self.repository.list_active_registrations(event_id)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["event_id", "user_id"])

        for reg in active_regs:
            e_id_str = str(reg.event_id)
            u_id_str = str(reg.user_id)

            if e_id_str.startswith(("=", "+", "-", "@")):
                e_id_str = "'" + e_id_str
            if u_id_str.startswith(("=", "+", "-", "@")):
                u_id_str = "'" + u_id_str

            writer.writerow([e_id_str, u_id_str])

        return output.getvalue()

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
