# Features: Implements meeting creation, lookup, and member management.

"""Meeting application service."""

from dataclasses import dataclass

from meeting_platform.application.access import (
    require_meeting,
    require_member,
)
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.domain.entities import (
    Issue,
    Meeting,
    MeetingJoinRequest,
    Member,
)
from meeting_platform.domain.enums import JoinRequestStatus, PlatformPermission
from meeting_platform.domain.errors import (
    ConflictError,
    NotFoundError,
    PermissionDenied,
)
from meeting_platform.domain.events import DomainEvent
from meeting_platform.domain.repositories import (
    IssueRepository,
    MeetingJoinRequestRepository,
    MeetingRepository,
    MemberRepository,
)
from meeting_platform.utils import new_id


@dataclass(frozen=True)
class BatchMemberResult:
    """Summarizes one batch member add operation."""

    added: list[str]
    existing: list[str]
    missing: list[str]


class MeetingService:
    """Coordinates meeting workflows."""

    def __init__(
        self,
        members: MemberRepository,
        meetings: MeetingRepository,
        issues: IssueRepository,
        dispatcher: EventDispatcher,
        join_requests: MeetingJoinRequestRepository | None = None,
    ) -> None:
        """Stores meeting dependencies."""

        self._members: MemberRepository = members
        self._meetings: MeetingRepository = meetings
        self._issues: IssueRepository = issues
        self._dispatcher: EventDispatcher = dispatcher
        self._join_requests: MeetingJoinRequestRepository | None = join_requests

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

    def search(self, member_id: str, query: str) -> list[Meeting]:
        """Finds meetings by partial title or id."""

        require_member(self._members, member_id)
        clean_query: str = query.strip().casefold()
        if not clean_query:
            return []
        # Match either the meeting title or its full/partial ID.
        matches: list[Meeting] = [
            meeting
            for meeting in self._meetings.list()
            if clean_query in meeting.title.casefold()
            or clean_query in meeting.id.casefold()
        ]
        return sorted(matches, key=lambda meeting: meeting.title.casefold())

    def request_join(self, actor_id: str, meeting_id: str) -> MeetingJoinRequest:
        """Creates a request for the current member to enter a meeting."""

        repository: MeetingJoinRequestRepository = self._require_join_requests()
        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        require_member(self._members, actor_id)
        # Existing members cannot request access again.
        if actor_id in meeting.member_ids:
            raise ConflictError("你已经加入此会议。")
        has_pending: bool = any(
            request.meeting_id == meeting.id
            and request.requester_id == actor_id
            and request.status is JoinRequestStatus.PENDING
            for request in repository.list()
        )
        # Allow only one unresolved request per member and meeting.
        if has_pending:
            raise ConflictError("你已提交过会议申请，请等待创建者处理。")
        request: MeetingJoinRequest = MeetingJoinRequest.create(meeting.id, actor_id)
        repository.save(request)
        self._dispatcher.dispatch(request.pull_events())
        return request

    def latest_request(
        self,
        actor_id: str,
        meeting_id: str,
    ) -> MeetingJoinRequest | None:
        """Returns the member's latest request for one meeting."""

        repository: MeetingJoinRequestRepository = self._require_join_requests()
        require_member(self._members, actor_id)
        matches: list[MeetingJoinRequest] = [
            request
            for request in repository.list()
            if request.meeting_id == meeting_id and request.requester_id == actor_id
        ]
        if not matches:
            return None
        return max(matches, key=lambda request: request.created_at)

    def list_pending_requests(self, owner_id: str) -> list[MeetingJoinRequest]:
        """Lists pending requests for meetings owned by one member."""

        repository: MeetingJoinRequestRepository = self._require_join_requests()
        require_member(self._members, owner_id)
        owned_ids: set[str] = {
            meeting.id
            for meeting in self._meetings.list()
            if meeting.created_by == owner_id
        }
        pending: list[MeetingJoinRequest] = [
            request
            for request in repository.list()
            if request.meeting_id in owned_ids
            and request.status is JoinRequestStatus.PENDING
        ]
        return sorted(pending, key=lambda request: request.created_at)

    def list_pending_requests_for_meeting(
        self,
        actor_id: str,
        meeting_id: str,
    ) -> list[MeetingJoinRequest]:
        """Lists pending requests visible on an issue message board."""

        repository: MeetingJoinRequestRepository = self._require_join_requests()
        meeting: Meeting = self.get(actor_id, meeting_id)
        pending: list[MeetingJoinRequest] = [
            request
            for request in repository.list()
            if request.meeting_id == meeting.id
            and request.status is JoinRequestStatus.PENDING
        ]
        return sorted(pending, key=lambda request: request.created_at)

    def approve_join_request(
        self,
        actor_id: str,
        meeting_id: str,
        request_id: str,
    ) -> Meeting:
        """Approves one request and adds the requester to the meeting."""

        repository: MeetingJoinRequestRepository = self._require_join_requests()
        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        # Only the meeting creator can resolve entry requests.
        meeting.require_owner(actor_id)
        request: MeetingJoinRequest = self._require_request(meeting, request_id)
        request.require_pending()
        target: Member = require_member(self._members, request.requester_id)
        meeting.add_member(actor_id, target.id)
        request.approve(actor_id)
        # Save both records before publishing their events.
        self._meetings.save(meeting)
        repository.save(request)
        events: list[DomainEvent] = meeting.pull_events()
        events.extend(request.pull_events())
        self._dispatcher.dispatch(events)
        return meeting

    def reject_join_request(
        self,
        actor_id: str,
        meeting_id: str,
        request_id: str,
    ) -> MeetingJoinRequest:
        """Rejects one request when the actor owns the meeting."""

        repository: MeetingJoinRequestRepository = self._require_join_requests()
        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        meeting.require_owner(actor_id)
        request: MeetingJoinRequest = self._require_request(meeting, request_id)
        request.reject(actor_id)
        repository.save(request)
        self._dispatcher.dispatch(request.pull_events())
        return request

    def add_member(self, actor_id: str, meeting_id: str, member_id: str) -> Meeting:
        """Adds an existing member to a meeting.

        Example:
            meetings.add_member(owner_id, meeting_id, new_member_id)
        """

        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        require_member(self._members, member_id)
        require_member(self._members, actor_id)
        meeting.add_member(actor_id, member_id)
        self._meetings.save(meeting)
        events: list[DomainEvent] = meeting.pull_events()
        self._dispatcher.dispatch(events)
        return meeting

    def add_members_by_usernames(
        self,
        actor_id: str,
        meeting_id: str,
        usernames: list[str],
    ) -> BatchMemberResult:
        """Adds a list of usernames and reports skipped or missing names.

        Example:
            result = meetings.add_members_by_usernames(
                owner_id, meeting.id, ["alice", "bob"]
            )
        """

        meeting: Meeting = require_meeting(self._meetings, meeting_id)
        meeting.require_owner(actor_id)
        members_by_name: dict[str, Member] = {
            member.username.casefold(): member for member in self._members.list()
        }
        added: list[str] = []
        existing: list[str] = []
        missing: list[str] = []
        seen: set[str] = set()
        for raw_name in usernames:
            name: str = raw_name.strip()
            key: str = name.casefold()
            # Ignore blank and duplicate names from the batch input.
            if not key or key in seen:
                continue
            seen.add(key)
            target: Member | None = members_by_name.get(key)
            if target is None:
                missing.append(name)
            elif target.id in meeting.member_ids:
                existing.append(target.username)
            else:
                meeting.add_member(actor_id, target.id)
                added.append(target.username)
        # Batch saves avoid rewriting the meeting for every username.
        if added:
            self._meetings.save(meeting)
            self._dispatcher.dispatch(meeting.pull_events())
        return BatchMemberResult(added=added, existing=existing, missing=missing)

    def _require_join_requests(self) -> MeetingJoinRequestRepository:
        """Returns the configured meeting request repository."""

        if self._join_requests is None:
            raise RuntimeError("会议申请存储尚未配置。")
        return self._join_requests

    def _require_request(
        self,
        meeting: Meeting,
        request_id: str,
    ) -> MeetingJoinRequest:
        """Returns a request belonging to one meeting."""

        request: MeetingJoinRequest | None = self._require_join_requests().get(
            request_id
        )
        if request is None or request.meeting_id != meeting.id:
            raise NotFoundError("未在该会议中找到加入申请。")
        return request
