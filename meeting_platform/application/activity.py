# Features: Records member activity from domain events.

"""Activity event handler."""

from meeting_platform.domain.entities import Activity, Member
from meeting_platform.domain.events import DomainEvent
from meeting_platform.domain.repositories import (
    ActivityRepository,
    MemberRepository,
)


class ActivityEventHandler:
    """Saves an activity record and updates the member history."""

    def __init__(
        self,
        member_repository: MemberRepository,
        activity_repository: ActivityRepository,
    ) -> None:
        """Stores repositories used by the handler."""

        self._members: MemberRepository = member_repository
        self._activities: ActivityRepository = activity_repository

    def handle(self, event: DomainEvent) -> None:
        """Records one event as activity.

        Example:
            activity_handler.handle(member.pull_events()[0])
        """

        activity: Activity = Activity.from_event(event)
        self._activities.save(activity)
        member: Member | None = self._members.get(event.actor_id)
        if member is None:
            return
        member.add_activity(activity.id)
        self._members.save(member)
