# Features: Implements meeting creation, lookup, and member management.

"""Meeting application service."""

from meeting_platform.application.access import (
    require_issue,
    require_member,
    require_meeting,
)
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.domain.entities import Issue, Meeting, Member
from meeting_platform.domain.enums import IssuePermission, PlatformPermission
from meeting_platform.domain.errors import PermissionDenied
from meeting_platform.domain.events import DomainEvent
from meeting_platform.domain.repositories import (
    IssueRepository,
    MeetingRepository,
    MemberRepository,
)
from meeting_platform.utils import new_id


class MeetingService:
    """Coordinates meeting workflows."""

    def __init__(
        self,
        members: MemberRepository,
        meetings: MeetingRepository,
        issues: IssueRepository,
        dispatcher: EventDispatcher,
    ) -> None:
        """Stores meeting dependencies."""

        self._members: MemberRepository = members
        self._meetings: MeetingRepository = meetings
        self._issues: IssueRepository = issues
        self._dispatcher: EventDispatcher = dispatcher

    def create(
        self,
        creator_id: str,
        title: str,
        description: str,
        scheduled_start: str,
        location: str,
        duration_minutes: int,
    ) -> Meeting:
        """Creates a meeting with exactly one root issue.

        Example:
            meeting = meetings.create(
                creator_id, "Planning", "Kickoff",
                "2026-01-01T09:00:00Z", "Room A", 60
            )
        """

        creator: Member = require_member(self._members, creator_id)
        if not creator.has_permission(PlatformPermission.CREATE_MEETING):
            raise PermissionDenied("当前成员无权创建会议。")

        meeting_id: str = new_id()
        root_issue: Issue = Issue.create(
            meeting_id=meeting_id,
            parent_issue_id=None,
            title=title,
            description=description,
            creator_id=creator_id,
        )
        meeting: Meeting = Meeting.create(
            title=title,
            description=description,
            scheduled_start=scheduled_start,
            location=location,
            duration_minutes=duration_minutes,
            creator_id=creator_id,
            root_issue_id=root_issue.id,
            meeting_id=meeting_id,
        )
        self._issues.save(root_issue)
        self._meetings.save(meeting)
        events: list[DomainEvent] = root_issue.pull_events()
        events.extend(meeting.pull_events())
        self._dispatcher.dispatch(events)
        return meeting

    def get(self, actor_id: str, meeting_id: str) -> Meeting:
        """Returns a meeting to one of its members."""

        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        require_member(self._members, actor_id)
        if actor_id not in meeting.member_ids:
            raise PermissionDenied("当前成员无权查看此会议。")
        return meeting

    def list_for_member(self, member_id: str) -> list[Meeting]:
        """Returns meetings that include a member."""

        require_member(self._members, member_id)
        all_meetings: list[Meeting] = self._meetings.list()
        result: list[Meeting] = [
            meeting for meeting in all_meetings if member_id in meeting.member_ids
        ]
        return result

    def add_member(self, actor_id: str, meeting_id: str, member_id: str) -> Meeting:
        """Adds an existing member to a meeting.

        Example:
            meetings.add_member(owner_id, meeting_id, new_member_id)
        """

        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        require_member(self._members, actor_id)
        require_member(self._members, member_id)
        if actor_id not in meeting.member_ids:
            raise PermissionDenied("当前成员无权管理此会议。")
        root_issue: Issue = require_issue(self._issues, meeting.root_issue_id)
        root_issue.require_permission(actor_id, IssuePermission.MANAGE_MEMBERS)
        meeting.add_member(actor_id, member_id)
        self._meetings.save(meeting)
        events: list[DomainEvent] = meeting.pull_events()
        self._dispatcher.dispatch(events)
        return meeting
