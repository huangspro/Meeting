# Features: Defines immutable activity records built from domain events.

"""Activity domain record."""

from dataclasses import dataclass

from meeting_platform.domain.events import DomainEvent
from meeting_platform.utils import new_id


@dataclass(frozen=True)
class Activity:
    """An immutable record of an important member operation."""

    id: str
    actor_id: str
    event_type: str
    payload: dict[str, str]
    occurred_at: str

    @classmethod
    def from_event(cls, event: DomainEvent) -> "Activity":
        """Builds an activity record from a domain event."""

        activity: Activity = cls(
            id=new_id(),
            actor_id=event.actor_id,
            event_type=event.event_type,
            payload=event.payload(),
            occurred_at=event.occurred_at,
        )
        return activity
