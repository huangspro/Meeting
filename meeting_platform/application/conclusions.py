# Features: Implements conclusion proposal and confirmation workflows.

"""Conclusion application service."""

from meeting_platform.application.access import (
    ensure_issue_access,
    ensure_parent_open,
    load_child_statuses,
    require_issue,
)
from meeting_platform.application.dispatcher import EventDispatcher
from meeting_platform.domain.entities import Conclusion, Issue
from meeting_platform.domain.enums import IssuePermission, IssueStatus
from meeting_platform.domain.errors import NotFoundError
from meeting_platform.domain.events import DomainEvent
from meeting_platform.domain.repositories import (
    ConclusionRepository,
    IssueRepository,
)


class ConclusionService:
    """Coordinates issue conclusions."""

    def __init__(
        self,
        issues: IssueRepository,
        conclusions: ConclusionRepository,
        dispatcher: EventDispatcher,
    ) -> None:
        """Stores conclusion dependencies."""

        self._issues: IssueRepository = issues
        self._conclusions: ConclusionRepository = conclusions
        self._dispatcher: EventDispatcher = dispatcher

    def propose(self, actor_id: str, issue_id: str, text: str) -> Conclusion:
        """Proposes the active conclusion for an issue.

        Example:
            conclusion = conclusions.propose(
                member_id, issue_id, "Approve the plan."
            )
        """

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.PROPOSE_CONCLUSION)
        issue.require_open()
        ensure_parent_open(self._issues, issue)
        conclusion: Conclusion = Conclusion.propose(issue.id, actor_id, text)
        issue.set_active_conclusion(actor_id, conclusion.id)
        self._conclusions.save(conclusion)
        self._issues.save(issue)
        events: list[DomainEvent] = conclusion.pull_events()
        self._dispatcher.dispatch(events)
        return conclusion

    def confirm(self, actor_id: str, issue_id: str, conclusion_id: str) -> Issue:
        """Confirms a conclusion after all sub-issues are closed.

        Example:
            concluded = conclusions.confirm(
                member_id, issue_id, conclusion_id
            )
        """

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.CONFIRM_CONCLUSION)
        issue.require_open()
        ensure_parent_open(self._issues, issue)
        conclusion: Conclusion = self._require_conclusion(issue, conclusion_id)
        statuses: dict[str, IssueStatus] = load_child_statuses(self._issues, issue)
        conclusion.confirm(actor_id, issue.member_ids)
        issue.mark_concluded(actor_id, conclusion.id, conclusion.status, statuses)
        self._conclusions.save(conclusion)
        self._issues.save(issue)
        events: list[DomainEvent] = conclusion.pull_events()
        events.extend(issue.pull_events())
        self._dispatcher.dispatch(events)
        return issue

    def get(self, actor_id: str, issue_id: str, conclusion_id: str) -> Conclusion:
        """Returns a conclusion visible to an issue member."""

        issue: Issue = require_issue(self._issues, issue_id)
        ensure_issue_access(issue, actor_id, IssuePermission.VIEW)
        return self._require_conclusion(issue, conclusion_id)

    def _require_conclusion(self, issue: Issue, conclusion_id: str) -> Conclusion:
        """Returns a conclusion that belongs to an issue."""

        conclusion: Conclusion | None = self._conclusions.get(conclusion_id)
        if conclusion is None or conclusion.issue_id != issue.id:
            raise NotFoundError("未在该议题中找到结论。")
        return conclusion
