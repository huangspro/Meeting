# Features: Provides session, form, permission, and flash helpers for pages.

"""Helpers shared by browser routes."""

from collections.abc import Callable

from flask import Response, current_app, flash, redirect, session, url_for

from meeting_platform.api.services import AppServices
from meeting_platform.domain.enums import IssuePermission
from meeting_platform.domain.errors import (
    AuthenticationError,
    DomainError,
    ValidationError,
)


def get_services() -> AppServices:
    """Returns application services from Flask extensions."""

    services: AppServices = current_app.extensions["services"]
    return services


def session_member_id() -> str | None:
    """Returns the signed-in member id when available."""

    member_id: object = session.get("member_id")
    if isinstance(member_id, str):
        return member_id
    return None


def active_member_id() -> str:
    """Returns the signed-in member id or raises an auth error."""

    member_id: str | None = session_member_id()
    if member_id is None:
        raise AuthenticationError("请先登录。")
    return member_id


def permission_values(values: list[str]) -> set[IssuePermission]:
    """Converts submitted permission names into enum values."""

    permissions: set[IssuePermission] = set()
    for value in values:
        try:
            permissions.add(IssuePermission(value))
        except ValueError as error:
            raise ValidationError("未知的议题权限。") from error
    return permissions


def finish_issue_action(
    action: Callable[[], str],
    success_message: str,
    fallback_issue_id: str,
) -> Response:
    """Runs one form action and redirects to the relevant issue.

    Example:
        return finish_issue_action(
            lambda: issue_id, "Saved.", issue_id
        )
    """

    target_issue_id: str = fallback_issue_id
    try:
        target_issue_id = action()
        flash(success_message, "success")
    except DomainError as error:
        flash(str(error), "error")
    response: Response = redirect(url_for("issue_page", issue_id=target_issue_id))
    return response
