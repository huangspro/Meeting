# Features: Tests browser pages and HTML form workflows.

"""Flask browser interface tests."""

import unittest
from tempfile import TemporaryDirectory

from flask import Flask, Response
from flask.testing import FlaskClient

from meeting_platform.api.app import create_app
from meeting_platform.api.services import AppServices
from meeting_platform.domain.entities import Issue, Meeting, Member, Poll


def _services(app: Flask) -> AppServices:
    """Returns application services from the test app."""

    services: AppServices = app.extensions["services"]
    return services


def _register(client: FlaskClient, username: str) -> Response:
    """Registers one member through the HTML form."""

    response: Response = client.post(
        "/register",
        data={
            "username": username,
            "display_name": username.title(),
            "email": f"{username}@example.com",
            "password": "password123",
        },
    )
    return response


class WebInterfaceTests(unittest.TestCase):
    """Tests browser routes and form actions."""

    def test_meeting_issue_chat_and_decisions(self) -> None:
        """Runs the main browser workflow from meeting to closure."""

        print("[test_web] meeting and issue workflow")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_app({"DATA_DIR": data_directory, "SECRET_KEY": "test"})
            client: FlaskClient = app.test_client()
            anonymous: Response = client.get("/")
            self.assertEqual(anonymous.status_code, 302)
            self.assertEqual(_register(client, "owner").status_code, 302)
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/meetings/new").status_code, 200)

            invalid: Response = client.post(
                "/meetings/new",
                data={
                    "title": "Invalid meeting",
                    "description": "",
                    "scheduled_start": "2026-12-30T10:00",
                    "location": "",
                    "duration_minutes": "not-a-number",
                },
            )
            self.assertEqual(invalid.status_code, 400)
            created: Response = client.post(
                "/meetings/new",
                data={
                    "title": "Testing Meeting",
                    "description": "Browser workflow",
                    "scheduled_start": "2026-12-30T10:00",
                    "location": "Room A",
                    "duration_minutes": "60",
                },
                follow_redirects=True,
            )
            self.assertIn("Testing Meeting", created.get_data(as_text=True))

            services: AppServices = _services(app)
            owner: Member = services.auth.find_by_username("owner")
            meetings: list[Meeting] = services.meetings.list_for_member(owner.id)
            root_id: str = meetings[0].root_issue_id
            root_page: Response = client.get(f"/issues/{root_id}")
            self.assertIn("消息", root_page.get_data(as_text=True))

            child_response: Response = client.post(
                f"/issues/{root_id}/sub-issues",
                data={
                    "title": "Budget",
                    "description": "Set the budget.",
                },
            )
            self.assertEqual(child_response.status_code, 302)
            location: str = child_response.headers["Location"]
            child_id: str = location.rstrip("/").rsplit("/", 1)[-1]
            child_page: Response = client.get(f"/issues/{child_id}")
            self.assertIn("Budget", child_page.get_data(as_text=True))

            bad_comment: Response = client.post(
                f"/issues/{child_id}/comments",
                data={"comment_type": "unknown", "text": "Test"},
                follow_redirects=True,
            )
            self.assertIn("未知的消息类型", bad_comment.get_data(as_text=True))
            posted: Response = client.post(
                f"/issues/{child_id}/comments",
                data={
                    "comment_type": "proposal",
                    "text": "Use plan A",
                    "attachment_names": "plan.pdf, chart.png",
                },
                follow_redirects=True,
            )
            comment_html: str = posted.get_data(as_text=True)
            self.assertIn("Use plan A", comment_html)
            self.assertIn("plan.pdf", comment_html)

            client.post(
                f"/issues/{child_id}/polls",
                data={
                    "question": "Which plan?",
                    "options": "Base\nPlus",
                },
            )
            polls: list[Poll] = services.polls.list_for_issue(owner.id, child_id)
            poll_id: str = polls[0].id
            voted: Response = client.post(
                f"/issues/{child_id}/polls/{poll_id}/vote",
                data={"option_id": "option_1"},
                follow_redirects=True,
            )
            self.assertIn("投票已记录", voted.get_data(as_text=True))
            client.post(f"/issues/{child_id}/polls/{poll_id}/close")

            client.post(
                f"/issues/{child_id}/conclusions",
                data={"text": "Use plan A."},
            )
            child: Issue = services.issues.get(owner.id, child_id)
            self.assertIsNotNone(child.conclusion_id)
            client.post(f"/issues/{child_id}/conclusions/{child.conclusion_id}/confirm")
            client.post(f"/issues/{child_id}/close")

            client.post(
                f"/issues/{root_id}/conclusions",
                data={"text": "Approve the budget."},
            )
            root: Issue = services.issues.get(owner.id, root_id)
            self.assertIsNotNone(root.conclusion_id)
            confirmed: Response = client.post(
                f"/issues/{root_id}/conclusions/{root.conclusion_id}/confirm",
                follow_redirects=True,
            )
            self.assertIn("结论已确认", confirmed.get_data(as_text=True))
            closed: Response = client.post(
                f"/issues/{root_id}/close", follow_redirects=True
            )
            self.assertIn("议题已关闭", closed.get_data(as_text=True))
            reopened: Response = client.post(
                f"/issues/{root_id}/reopen", follow_redirects=True
            )
            self.assertIn("议题已重新打开", reopened.get_data(as_text=True))

            missing_api: Response = client.get("/api/meetings")
            self.assertEqual(missing_api.status_code, 404)

    def test_issue_member_permissions(self) -> None:
        """Checks meeting member addition and issue permission forms."""

        print("[test_web] issue permission forms")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_app({"DATA_DIR": data_directory, "SECRET_KEY": "test"})
            owner_client: FlaskClient = app.test_client()
            _register(owner_client, "owner")
            owner_client.post(
                "/meetings/new",
                data={
                    "title": "Team Meeting",
                    "description": "Permissions",
                    "scheduled_start": "2026-12-30T10:00",
                    "location": "Room A",
                    "duration_minutes": "30",
                },
            )
            services: AppServices = _services(app)
            owner: Member = services.auth.find_by_username("owner")
            meeting: Meeting = services.meetings.list_for_member(owner.id)[0]
            root_id: str = meeting.root_issue_id

            member_client: FlaskClient = app.test_client()
            _register(member_client, "member")
            member: Member = services.auth.find_by_username("member")
            added: Response = owner_client.post(
                f"/meetings/{meeting.id}/members",
                data={"username": "member", "return_issue_id": root_id},
                follow_redirects=True,
            )
            self.assertIn("成员已添加到当前议题", added.get_data(as_text=True))
            self.assertIn("Member", added.get_data(as_text=True))
            updated_issue: Issue = services.issues.get(owner.id, root_id)
            self.assertIn(member.id, updated_issue.member_ids)
            saved: Response = owner_client.post(
                f"/issues/{root_id}/members",
                data={
                    "member_id": member.id,
                    "permissions": ["view", "comment", "vote"],
                },
                follow_redirects=True,
            )
            self.assertIn("议题权限已更新", saved.get_data(as_text=True))

            member_page: Response = member_client.get(f"/issues/{root_id}")
            member_html: str = member_page.get_data(as_text=True)
            self.assertEqual(member_page.status_code, 200)
            self.assertNotIn("编辑议题", member_html)
            allowed: Response = member_client.post(
                f"/issues/{root_id}/comments",
                data={"comment_type": "question", "text": "When?"},
                follow_redirects=True,
            )
            self.assertIn("消息已发送", allowed.get_data(as_text=True))
            denied: Response = member_client.post(
                f"/issues/{root_id}/sub-issues",
                data={"title": "Blocked", "description": "No permission"},
                follow_redirects=True,
            )
            self.assertIn("缺少执行此操作所需的权限", denied.get_data(as_text=True))
