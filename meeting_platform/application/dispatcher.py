# Features: Dispatches domain events to registered application handlers.

"""Synchronous domain event dispatcher."""

from collections.abc import Callable
from typing import TypeAlias

from meeting_platform.domain.events import DomainEvent

EventHandler: TypeAlias = Callable[[DomainEvent], None]


class EventDispatcher:
    """Routes domain events to secondary operation handlers.

    Example:
        dispatcher = EventDispatcher()
        dispatcher.register(MemberRegistered, handler.handle)
        dispatcher.dispatch(member.pull_events())
    """

    def __init__(self) -> None:
        """Creates an empty handler registry."""

        self._handlers: dict[type[DomainEvent], list[EventHandler]] = {}

    def register(self, event_type: type[DomainEvent], handler: EventHandler) -> None:
        """Registers a handler for an event type."""

        handlers: list[EventHandler] = self._handlers.setdefault(event_type, [])
        handlers.append(handler)

    def dispatch(self, events: list[DomainEvent]) -> None:
        """Dispatches each event after core state has been saved."""

        for event in events:
            for event_type, handlers in self._handlers.items():
                is_matching: bool = isinstance(event, event_type)
                if is_matching:
                    for handler in handlers:
                        handler(event)
