# Features: Tests browser pages and HTML form workflows.

"""Flask browser interface tests."""

import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask, Response
from flask.testing import FlaskClient

from meeting_platform.api.app import create_app
from meeting_platform.api.services import AppServices
from meeting_platform.domain.entities import Issue, Meeting, Member, Poll
from meeting_platform.domain.enums import IssuePermission
from meeting_platform.domain.errors import PermissionDenied
from meeting_platform.infrastructure.csv_repositories import CsvStorage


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

            other_client: FlaskClient = app.test_client()
            _register(other_client, "other")
            other: Member = services.auth.find_by_username("other")
            owner_client.post(
                f"/meetings/{meeting.id}/members",
                data={"username": "other"},
            )
            services.issues.add_member(
                owner.id,
                root_id,
                member.id,
                {IssuePermission.VIEW, IssuePermission.MANAGE_MEMBERS},
            )
            with self.assertRaises(PermissionDenied):
                services.issues.add_member(
                    member.id,
                    root_id,
                    other.id,
                    {IssuePermission.VIEW, IssuePermission.COMMENT},
                )
            denied_add: Response = member_client.post(
                f"/meetings/{meeting.id}/members",
                data={"username": "other", "return_issue_id": root_id},
                follow_redirects=True,
            )
            self.assertIn("只有议题创建者可以执行此操作", denied_add.get_data(as_text=True))

    def test_join_requests_withdrawals_and_owner_deletions(self) -> None:
        """Checks membership requests, withdrawal, and owner delete controls."""

        print("[test_web] join requests and owner deletions")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_app({"DATA_DIR": data_directory, "SECRET_KEY": "test"})
            owner_client: FlaskClient = app.test_client()
            _register(owner_client, "owner")
            owner_client.post(
                "/meetings/new",
                data={
                    "title": "Membership",
                    "description": "Join requests",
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
            owner_client.post(
                f"/meetings/{meeting.id}/members",
                data={"username": "member"},
            )

            access_redirect: Response = member_client.get(f"/issues/{root_id}")
            self.assertEqual(access_redirect.status_code, 302)
            self.assertIn(f"/issues/{root_id}/join", access_redirect.headers["Location"])
            join_page: Response = member_client.get(f"/issues/{root_id}/join")
            self.assertIn("申请加入此议题", join_page.get_data(as_text=True))

            submitted: Response = member_client.post(
                f"/issues/{root_id}/join-requests",
                follow_redirects=True,
            )
            self.assertIn("等待议题创建者处理", submitted.get_data(as_text=True))
            requests = services.issues.list_join_requests(owner.id, root_id)
            self.assertEqual(len(requests), 1)
            request_id: str = requests[0].id

            board: Response = owner_client.get(f"/issues/{root_id}")
            board_html: str = board.get_data(as_text=True)
            self.assertIn("加入申请", board_html)
            self.assertIn("同意", board_html)
            self.assertIn("拒绝", board_html)
            self.assertIn(f"/join-requests/{request_id}/approve", board_html)

            forbidden: Response = member_client.post(
                f"/issues/{root_id}/join-requests/{request_id}/approve",
                follow_redirects=True,
            )
            self.assertIn("只有议题创建者可以执行此操作", forbidden.get_data(as_text=True))

            approved: Response = owner_client.post(
                f"/issues/{root_id}/join-requests/{request_id}/approve",
                follow_redirects=True,
            )
            self.assertIn("已同意加入申请", approved.get_data(as_text=True))
            self.assertIn(member.id, services.issues.get(owner.id, root_id).member_ids)

            rejectee_client: FlaskClient = app.test_client()
            _register(rejectee_client, "rejectee")
            rejectee: Member = services.auth.find_by_username("rejectee")
            owner_client.post(
                f"/meetings/{meeting.id}/members",
                data={"username": "rejectee"},
            )
            rejected_request = services.issues.request_join(rejectee.id, root_id)
            rejected: Response = owner_client.post(
                f"/issues/{root_id}/join-requests/{rejected_request.id}/reject",
                follow_redirects=True,
            )
            self.assertIn("已拒绝加入申请", rejected.get_data(as_text=True))
            self.assertNotIn(
                rejectee.id, services.issues.get(owner.id, root_id).member_ids
            )

            member_comment = services.comments.add(
                member.id, root_id, "question", "Member message"
            )
            owner_comment = services.comments.add(
                owner.id, root_id, "proposal", "Owner message"
            )

            with self.assertRaises(PermissionDenied):
                services.comments.withdraw(member.id, root_id, owner_comment.id)
            withdrawn: Response = member_client.post(
                f"/issues/{root_id}/comments/{member_comment.id}/withdraw",
                follow_redirects=True,
            )
            self.assertIn("消息已撤回", withdrawn.get_data(as_text=True))
            self.assertNotIn(
                "Member message",
                member_client.get(f"/issues/{root_id}").get_data(as_text=True),
            )

            second_member_comment = services.comments.add(
                member.id, root_id, "objection", "Delete this message"
            )
            deleted_member_message: Response = owner_client.post(
                f"/issues/{root_id}/comments/{second_member_comment.id}/delete",
                follow_redirects=True,
            )
            self.assertIn("消息已删除", deleted_member_message.get_data(as_text=True))
            self.assertIsNone(
                CsvStorage(data_directory).comments.get(second_member_comment.id)
            )

            deleted_message: Response = owner_client.post(
                f"/issues/{root_id}/comments/{owner_comment.id}/delete",
                follow_redirects=True,
            )
            self.assertIn("消息已删除", deleted_message.get_data(as_text=True))
            self.assertEqual(services.comments.list_for_issue(owner.id, root_id), [])

            services.issues.add_member(
                owner.id,
                root_id,
                member.id,
                {
                    IssuePermission.VIEW,
                    IssuePermission.COMMENT,
                    IssuePermission.MANAGE_POLLS,
                },
            )
            poll: Poll = services.polls.create(
                member.id, root_id, "Delete this?", ["Yes", "No"]
            )
            with self.assertRaises(PermissionDenied):
                services.polls.delete(member.id, root_id, poll.id)
            deleted_poll: Response = owner_client.post(
                f"/issues/{root_id}/polls/{poll.id}/delete",
                follow_redirects=True,
            )
            self.assertIn("投票已删除", deleted_poll.get_data(as_text=True))
            self.assertEqual(services.polls.list_for_issue(owner.id, root_id), [])

            removed: Response = owner_client.post(
                f"/issues/{root_id}/members/{member.id}/remove",
                follow_redirects=True,
            )
            self.assertIn("成员已移除", removed.get_data(as_text=True))
            self.assertNotIn(member.id, services.issues.get(owner.id, root_id).member_ids)

    def test_multiple_attachments_are_reviewable_and_deleted_with_message(self) -> None:
        """Checks issue-folder storage, attachment links, access, and cleanup."""

        print("[test_web] issue attachments")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_app({"DATA_DIR": data_directory, "SECRET_KEY": "test"})
            owner_client: FlaskClient = app.test_client()
            _register(owner_client, "owner")
            owner_client.post(
                "/meetings/new",
                data={
                    "title": "Files",
                    "description": "Attachment review",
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
            owner_client.post(
                f"/meetings/{meeting.id}/members",
                data={"username": "member"},
            )
            services.issues.add_member(owner.id, root_id, member.id)

            posted: Response = owner_client.post(
                f"/issues/{root_id}/comments",
                data={
                    "comment_type": "data_supplement",
                    "text": "Please review the files",
                    "attachments": [
                        (BytesIO(b"fake-png-data"), "chart.png", "image/png"),
                        (BytesIO(b"%PDF-1.4 test"), "report.pdf", "application/pdf"),
                    ],
                },
                content_type="multipart/form-data",
                follow_redirects=True,
            )
            html: str = posted.get_data(as_text=True)
            self.assertIn("Please review the files", html)
            self.assertIn("chart.png", html)
            self.assertIn("report.pdf", html)
            self.assertIn("文件审阅", html)
            self.assertIn("2 个附件", html)

            attachments = services.attachments.list_for_issue(owner.id, root_id)
            self.assertEqual(
                {attachment.original_name for attachment in attachments},
                {"chart.png", "report.pdf"},
            )
            issue_folder: Path = Path(data_directory) / "attachments" / root_id
            self.assertTrue(issue_folder.is_dir())
            self.assertEqual(len(list(issue_folder.iterdir())), 2)
            for attachment in attachments:
                self.assertTrue((issue_folder / attachment.stored_name).is_file())
                self.assertIn(
                    f"/issues/{root_id}/attachments/{attachment.id}",
                    html,
                )

            image_attachment = next(
                attachment
                for attachment in attachments
                if attachment.original_name == "chart.png"
            )
            member_view: Response = member_client.get(
                f"/issues/{root_id}/attachments/{image_attachment.id}"
            )
            self.assertEqual(member_view.status_code, 200)
            self.assertEqual(member_view.data, b"fake-png-data")
            member_view.close()

            outsider_client: FlaskClient = app.test_client()
            _register(outsider_client, "outsider")
            denied: Response = outsider_client.get(
                f"/issues/{root_id}/attachments/{image_attachment.id}"
            )
            self.assertEqual(denied.status_code, 403)

            comments = services.comments.list_for_issue(owner.id, root_id)
            deleted: Response = owner_client.post(
                f"/issues/{root_id}/comments/{comments[0].id}/delete",
                follow_redirects=True,
            )
            self.assertIn("消息已删除", deleted.get_data(as_text=True))
            self.assertEqual(
                services.attachments.list_for_issue(owner.id, root_id), []
            )
            self.assertEqual(list(issue_folder.iterdir()), [])
            self.assertEqual(CsvStorage(data_directory).attachments.list(), [])
