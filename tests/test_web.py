# Features: Tests browser pages and HTML form workflows.

"""Flask browser interface tests."""

import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask, Response
from flask.testing import FlaskClient

from meeting_platform.api.app import create_app
from meeting_platform.api.services import AppServices
from meeting_platform.application.ports import IncomingAttachment
from meeting_platform.domain.entities import (
    Issue,
    Meeting,
    MeetingJoinRequest,
    Member,
    Poll,
)
from meeting_platform.domain.enums import IssuePermission
from meeting_platform.domain.errors import PermissionDenied
from meeting_platform.infrastructure.csv_repositories import CsvStorage
from tests.fakes import RecordingEmailSender


def _test_app(data_directory: str, registration_mode: int = 1) -> Flask:
    """Creates a test app with a recording email sender."""

    return create_app(
        {
            "DATA_DIR": data_directory,
            "SECRET_KEY": "test",
            "EMAIL_SENDER": RecordingEmailSender(),
            "REGISTRATION_MODE": registration_mode,
        }
    )


def _services(app: Flask) -> AppServices:
    """Returns application services from the test app."""

    services: AppServices = app.extensions["services"]
    return services


def _register(client: FlaskClient, username: str) -> Response:
    """Registers one member through the email verification form."""

    response: Response = client.post(
        "/register",
        data={
            "username": username,
            "display_name": username.title(),
            "email": f"{username}@example.com",
            "password": "password123",
        },
    )
    if (
        response.status_code != 302
        or "/register/verify" not in response.headers["Location"]
    ):
        return response
    sender: RecordingEmailSender = client.application.extensions["email_sender"]
    return client.post("/register/verify", data={"code": sender.last_code()})


class WebInterfaceTests(unittest.TestCase):
    """Tests browser routes and form actions."""

    def test_registration_mode_two_skips_email_verification(self) -> None:
        """Registers and signs in directly in mode two."""

        print("[test_web] direct registration mode")
        with TemporaryDirectory() as data_directory:
            app: Flask = _test_app(data_directory, registration_mode=2)
            client: FlaskClient = app.test_client()
            page: Response = client.get("/register")
            self.assertIn("无需邮箱验证", page.get_data(as_text=True))
            registered: Response = client.post(
                "/register",
                data={
                    "username": "direct",
                    "display_name": "Direct User",
                    "email": "direct@example.com",
                    "password": "password123",
                },
            )
            self.assertEqual(registered.status_code, 302)
            self.assertEqual(registered.headers["Location"], "/")
            self.assertEqual(client.get("/").status_code, 200)
            sender: RecordingEmailSender = app.extensions["email_sender"]
            self.assertEqual(sender.messages, [])

    def test_archive_meeting_and_delete_permissions(self) -> None:
        """Checks JSON archive download and cascading meeting deletion."""

        print("[test_web] meeting archive and deletion")
        with TemporaryDirectory() as data_directory:
            app: Flask = _test_app(data_directory)
            owner_client: FlaskClient = app.test_client()
            _register(owner_client, "owner")
            owner_client.post(
                "/meetings/new",
                data={
                    "title": "Archive Meeting",
                    "description": "Archive test",
                    "scheduled_start": "2027-01-02T10:00",
                    "location": "Room A",
                    "duration_minutes": "30",
                },
            )
            services: AppServices = _services(app)
            owner: Member = services.auth.find_by_username("owner")
            meeting: Meeting = services.meetings.list_for_member(owner.id)[0]
            child: Issue = services.issues.create_sub_issue(
                owner.id,
                meeting.id,
                meeting.root_issue_id,
                "Archive Child",
                "Child for archive",
            )
            services.comments.add(owner.id, child.id, "question", "Archive message")
            services.polls.create(owner.id, child.id, "Archive poll?", ["Yes", "No"])

            member_client: FlaskClient = app.test_client()
            _register(member_client, "member")
            member: Member = services.auth.find_by_username("member")
            services.meetings.add_member(owner.id, meeting.id, member.id)

            forbidden: Response = member_client.get(f"/meetings/{meeting.id}/archive")
            self.assertEqual(forbidden.status_code, 403)
            archive: Response = owner_client.get(f"/meetings/{meeting.id}/archive")
            self.assertEqual(archive.status_code, 200)
            self.assertIn(
                f"meeting-{meeting.id}.json",
                archive.headers["Content-Disposition"],
            )
            data: dict[str, object] = json.loads(archive.get_data(as_text=True))
            self.assertEqual(data["format"], "meeting-archive")
            self.assertEqual(data["meeting"]["id"], meeting.id)
            tree: dict[str, object] = data["issue_tree"]
            self.assertEqual(tree["children"][0]["id"], child.id)
            child_data: dict[str, object] = next(
                item for item in data["issues"] if item["id"] == child.id
            )
            self.assertEqual(child_data["comments"][0]["text"], "Archive message")
            self.assertEqual(child_data["polls"][0]["question"], "Archive poll?")
            self.assertIsNotNone(CsvStorage(data_directory).issues.get(child.id))

            denied_delete: Response = member_client.post(
                f"/meetings/{meeting.id}/delete", follow_redirects=True
            )
            self.assertIn("只有会议创建者", denied_delete.get_data(as_text=True))
            self.assertIsNotNone(CsvStorage(data_directory).meetings.get(meeting.id))
            deleted: Response = owner_client.post(
                f"/meetings/{meeting.id}/delete", follow_redirects=True
            )
            self.assertIn("会议已删除", deleted.get_data(as_text=True))
            storage: CsvStorage = CsvStorage(data_directory)
            self.assertIsNone(storage.meetings.get(meeting.id))
            self.assertIsNone(storage.issues.get(meeting.root_issue_id))
            self.assertIsNone(storage.issues.get(child.id))
            self.assertEqual(storage.comments.list(), [])
            self.assertEqual(storage.polls.list(), [])

    def test_issue_delete_permissions_and_subtree_cleanup(self) -> None:
        """Checks issue creator and meeting creator deletion rights."""

        print("[test_web] issue deletion permissions")
        with TemporaryDirectory() as data_directory:
            app: Flask = _test_app(data_directory)
            owner_client: FlaskClient = app.test_client()
            _register(owner_client, "owner")
            owner_client.post(
                "/meetings/new",
                data={
                    "title": "Issue Delete Meeting",
                    "description": "Issue deletion",
                    "scheduled_start": "2027-01-02T10:00",
                    "location": "Room A",
                    "duration_minutes": "30",
                },
            )
            services: AppServices = _services(app)
            owner: Member = services.auth.find_by_username("owner")
            meeting: Meeting = services.meetings.list_for_member(owner.id)[0]
            member_client: FlaskClient = app.test_client()
            _register(member_client, "member")
            member: Member = services.auth.find_by_username("member")
            services.meetings.add_member(owner.id, meeting.id, member.id)
            services.issues.add_member(
                owner.id,
                meeting.root_issue_id,
                member.id,
                {IssuePermission.VIEW, IssuePermission.CREATE_SUB_ISSUE},
            )
            child: Issue = services.issues.create_sub_issue(
                member.id,
                meeting.id,
                meeting.root_issue_id,
                "Member Child",
                "Owned by member",
            )
            grandchild: Issue = services.issues.create_sub_issue(
                member.id,
                meeting.id,
                child.id,
                "Member Grandchild",
                "Nested issue",
            )
            attachment_comment = services.comments.add(
                member.id,
                child.id,
                "data_supplement",
                "Nested files",
                attachments=[IncomingAttachment("nested.txt", "text/plain", b"nested")],
            )
            services.polls.create(member.id, child.id, "Nested poll?", ["Yes", "No"])
            attachment = CsvStorage(data_directory).attachments.list()[0]
            file_path: Path = (
                Path(data_directory) / "attachments" / child.id / attachment.stored_name
            )
            self.assertTrue(file_path.is_file())

            deleted_child: Response = member_client.post(
                f"/issues/{child.id}/delete", follow_redirects=True
            )
            self.assertIn("议题及其子议题已删除", deleted_child.get_data(as_text=True))
            storage: CsvStorage = CsvStorage(data_directory)
            self.assertIsNone(storage.issues.get(child.id))
            self.assertIsNone(storage.issues.get(grandchild.id))
            self.assertIsNone(storage.comments.get(attachment_comment.id))
            self.assertEqual(storage.polls.list(), [])
            self.assertEqual(storage.attachments.list(), [])
            self.assertFalse(file_path.exists())
            root: Issue = services.issues.get(owner.id, meeting.root_issue_id)
            self.assertNotIn(child.id, root.child_ids)

            second_child: Issue = services.issues.create_sub_issue(
                member.id,
                meeting.id,
                meeting.root_issue_id,
                "Owner Deletes",
                "Deleted by meeting creator",
            )
            owner_deleted: Response = owner_client.post(
                f"/issues/{second_child.id}/delete", follow_redirects=True
            )
            self.assertIn("议题及其子议题已删除", owner_deleted.get_data(as_text=True))
            self.assertIsNone(CsvStorage(data_directory).issues.get(second_child.id))

            root_denied: Response = owner_client.post(
                f"/issues/{meeting.root_issue_id}/delete", follow_redirects=True
            )
            self.assertIn("不能单独删除根议题", root_denied.get_data(as_text=True))

    def test_email_codes_and_password_management(self) -> None:
        """Checks registration OTP, password change, and password reset."""

        print("[test_web] email codes and passwords")
        with TemporaryDirectory() as data_directory:
            app: Flask = _test_app(data_directory)
            client: FlaskClient = app.test_client()
            self.assertEqual(client.get("/register").status_code, 200)
            registration: Response = client.post(
                "/register",
                data={
                    "username": "alice",
                    "display_name": "Alice",
                    "email": "alice@example.com",
                    "password": "password123",
                },
            )
            self.assertEqual(registration.status_code, 302)
            self.assertIn("/register/verify", registration.headers["Location"])
            sender: RecordingEmailSender = app.extensions["email_sender"]
            code: str = sender.last_code()
            self.assertEqual(client.get("/").status_code, 302)
            resend: Response = client.post(
                "/register/verify/resend", follow_redirects=True
            )
            self.assertIn("1 分钟", resend.get_data(as_text=True))
            wrong: Response = client.post(
                "/register/verify",
                data={"code": "000000" if code != "000000" else "111111"},
            )
            self.assertEqual(wrong.status_code, 400)
            self.assertIn("验证码错误", wrong.get_data(as_text=True))
            verified: Response = client.post("/register/verify", data={"code": code})
            self.assertEqual(verified.status_code, 302)
            self.assertEqual(client.get("/").status_code, 200)

            bad_change: Response = client.post(
                "/account/password",
                data={
                    "current_password": "wrong-password",
                    "new_password": "newpassword123",
                    "confirm_password": "newpassword123",
                },
            )
            self.assertEqual(bad_change.status_code, 400)
            self.assertIn("当前密码错误", bad_change.get_data(as_text=True))
            changed: Response = client.post(
                "/account/password",
                data={
                    "current_password": "password123",
                    "new_password": "newpassword123",
                    "confirm_password": "newpassword123",
                },
                follow_redirects=True,
            )
            self.assertIn("密码已修改", changed.get_data(as_text=True))
            client.post("/logout")
            old_login: Response = client.post(
                "/login", data={"username": "alice", "password": "password123"}
            )
            self.assertEqual(old_login.status_code, 401)
            self.assertEqual(
                client.post(
                    "/login",
                    data={"username": "alice", "password": "newpassword123"},
                ).status_code,
                302,
            )
            client.post("/logout")

            forgot: Response = client.post(
                "/forgot-password", data={"email": "alice@example.com"}
            )
            self.assertEqual(forgot.status_code, 302)
            reset_code: str = sender.last_code()
            reset_resend: Response = client.post(
                "/reset-password/resend", follow_redirects=True
            )
            self.assertIn("1 分钟", reset_resend.get_data(as_text=True))
            reset: Response = client.post(
                "/reset-password",
                data={
                    "code": reset_code,
                    "new_password": "resetpassword123",
                    "confirm_password": "resetpassword123",
                },
            )
            self.assertEqual(reset.status_code, 302)
            self.assertEqual(
                client.post(
                    "/login",
                    data={"username": "alice", "password": "resetpassword123"},
                ).status_code,
                302,
            )

    def test_meeting_issue_chat_and_decisions(self) -> None:
        """Runs the main browser workflow from meeting to closure."""

        print("[test_web] meeting and issue workflow")
        with TemporaryDirectory() as data_directory:
            app: Flask = _test_app(data_directory)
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
            root_html: str = root_page.get_data(as_text=True)
            self.assertIn("消息", root_html)
            self.assertIn('id="poll-list"', root_html)
            issue_script: Response = client.get("/static/js/issue.js")
            script_text: str = issue_script.get_data(as_text=True)
            self.assertIn("refreshDynamicContent", script_text)
            self.assertIn('cache: "no-store"', script_text)
            self.assertIn("}, 5000);", script_text)
            issue_script.close()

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
            self.assertIn("message-type-proposal", comment_html)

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
            app: Flask = _test_app(data_directory)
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
            self.assertNotIn(f"/issues/{root_id}/conclusions", member_html)
            denied_conclusion: Response = member_client.post(
                f"/issues/{root_id}/conclusions",
                data={"text": "Member conclusion"},
                follow_redirects=True,
            )
            self.assertIn(
                "只有议题创建者可以执行此操作",
                denied_conclusion.get_data(as_text=True),
            )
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
            self.assertIn(
                "只有议题创建者可以执行此操作", denied_add.get_data(as_text=True)
            )

    def test_meeting_search_requests_and_member_forms(self) -> None:
        """Checks meeting search, entry requests, and owner member forms."""

        print("[test_web] meeting search and member requests")
        with TemporaryDirectory() as data_directory:
            app: Flask = _test_app(data_directory)
            owner_client: FlaskClient = app.test_client()
            _register(owner_client, "owner")
            owner_client.post(
                "/meetings/new",
                data={
                    "title": "Searchable Planning",
                    "description": "Search and request test",
                    "scheduled_start": "2026-12-31T10:00",
                    "location": "Room A",
                    "duration_minutes": "30",
                },
            )
            services: AppServices = _services(app)
            owner: Member = services.auth.find_by_username("owner")
            meeting: Meeting = services.meetings.list_for_member(owner.id)[0]
            child: Issue = services.issues.create_sub_issue(
                owner.id,
                meeting.id,
                meeting.root_issue_id,
                "Child Issue",
                "Second issue message board",
            )

            searcher_client: FlaskClient = app.test_client()
            _register(searcher_client, "searcher")
            searcher: Member = services.auth.find_by_username("searcher")
            title_search: Response = searcher_client.get("/?q=Searchable")
            title_html: str = title_search.get_data(as_text=True)
            self.assertIn("Searchable Planning", title_html)
            self.assertIn(meeting.id, title_html)
            self.assertIn("申请进入会议", title_html)
            id_search: Response = searcher_client.get(f"/?q={meeting.id}")
            self.assertIn("Searchable Planning", id_search.get_data(as_text=True))

            requested: Response = searcher_client.post(
                f"/meetings/{meeting.id}/join-requests",
                follow_redirects=True,
            )
            self.assertIn("会议申请已提交", requested.get_data(as_text=True))
            request_id: str = services.meetings.latest_request(
                searcher.id, meeting.id
            ).id
            owner_home: Response = owner_client.get("/")
            owner_html: str = owner_home.get_data(as_text=True)
            self.assertIn("请求进入会议", owner_html)
            self.assertIn("Searcher", owner_html)
            self.assertIn(
                f"/meetings/{meeting.id}/join-requests/{request_id}/approve",
                owner_html,
            )
            for issue_id in (meeting.root_issue_id, child.id):
                issue_page: Response = owner_client.get(f"/issues/{issue_id}")
                issue_html: str = issue_page.get_data(as_text=True)
                self.assertIn("申请进入会议", issue_html)
                self.assertIn("Searcher", issue_html)
                self.assertIn('class="small-button approve-button"', issue_html)
                self.assertIn('class="secondary-button small"', issue_html)
                self.assertIn(
                    f"/meetings/{meeting.id}/join-requests/{request_id}/approve",
                    issue_html,
                )

            forbidden: Response = searcher_client.post(
                f"/meetings/{meeting.id}/join-requests/{request_id}/approve",
                follow_redirects=True,
            )
            self.assertIn(
                "只有会议创建者可以执行此操作", forbidden.get_data(as_text=True)
            )
            approved: Response = owner_client.post(
                f"/meetings/{meeting.id}/join-requests/{request_id}/approve",
                data={"return_issue_id": child.id},
                follow_redirects=True,
            )
            self.assertIn("已同意会议申请", approved.get_data(as_text=True))
            self.assertIn("Child Issue", approved.get_data(as_text=True))
            self.assertNotIn(
                "申请进入会议",
                owner_client.get(f"/issues/{meeting.root_issue_id}").get_data(
                    as_text=True
                ),
            )
            self.assertIn(
                searcher.id, services.meetings.get(owner.id, meeting.id).member_ids
            )

            reject_client: FlaskClient = app.test_client()
            _register(reject_client, "rejectee")
            rejectee: Member = services.auth.find_by_username("rejectee")
            rejected_request: MeetingJoinRequest = services.meetings.request_join(
                rejectee.id, meeting.id
            )
            rejected: Response = owner_client.post(
                f"/meetings/{meeting.id}/join-requests/{rejected_request.id}/reject",
                follow_redirects=True,
            )
            self.assertIn("已拒绝会议申请", rejected.get_data(as_text=True))
            self.assertNotIn(
                rejectee.id,
                services.meetings.get(owner.id, meeting.id).member_ids,
            )

            for username in ("manual", "batch1", "batch2"):
                _register(app.test_client(), username)
            manual: Member = services.auth.find_by_username("manual")
            added: Response = owner_client.post(
                f"/meetings/{meeting.id}/members",
                data={"username": manual.username},
                follow_redirects=True,
            )
            self.assertIn("会议成员已保存", added.get_data(as_text=True))
            batched: Response = owner_client.post(
                f"/meetings/{meeting.id}/members/batch",
                data={"usernames": "batch1, batch2\nmissing"},
                follow_redirects=True,
            )
            batch_html: str = batched.get_data(as_text=True)
            self.assertIn("已添加 2 位成员", batch_html)
            self.assertIn("未找到：missing", batch_html)
            updated: Meeting = services.meetings.get(owner.id, meeting.id)
            for username in ("manual", "batch1", "batch2"):
                member: Member = services.auth.find_by_username(username)
                self.assertIn(member.id, updated.member_ids)

            denied_batch: Response = searcher_client.post(
                f"/meetings/{meeting.id}/members/batch",
                data={"usernames": "manual"},
                follow_redirects=True,
            )
            self.assertIn(
                "只有会议创建者可以执行此操作",
                denied_batch.get_data(as_text=True),
            )

    def test_join_requests_withdrawals_and_owner_deletions(self) -> None:
        """Checks membership requests, withdrawal, and owner delete controls."""

        print("[test_web] join requests and owner deletions")
        with TemporaryDirectory() as data_directory:
            app: Flask = _test_app(data_directory)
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
            self.assertIn(
                f"/issues/{root_id}/join", access_redirect.headers["Location"]
            )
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
            self.assertIn(
                "只有议题创建者可以执行此操作", forbidden.get_data(as_text=True)
            )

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
            self.assertNotIn(
                member.id, services.issues.get(owner.id, root_id).member_ids
            )

    def test_multiple_attachments_are_reviewable_and_deleted_with_message(self) -> None:
        """Checks issue-folder storage, attachment links, access, and cleanup."""

        print("[test_web] issue attachments")
        with TemporaryDirectory() as data_directory:
            app: Flask = _test_app(data_directory)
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
            composer_position: int = html.index('class="composer"')
            side_stack_position: int = html.index('class="side-stack"')
            attachments_position: int = html.index('id="attachment-review"')
            self.assertGreater(side_stack_position, composer_position)
            self.assertGreater(attachments_position, side_stack_position)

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
            self.assertEqual(services.attachments.list_for_issue(owner.id, root_id), [])
            self.assertEqual(list(issue_folder.iterdir()), [])
            self.assertEqual(CsvStorage(data_directory).attachments.list(), [])
