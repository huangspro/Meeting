# Features: Tests issue access, permission, attachment, poll, and delete routes.

"""Issue route tests."""

import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask, Response
from flask.testing import FlaskClient

from meeting_platform.api.services import AppServices
from meeting_platform.domain.entities import Attachment, Meeting, Member, Poll
from meeting_platform.domain.enums import IssuePermission
from meeting_platform.infrastructure.csv_repositories import CsvStorage
from tests.helpers import create_test_app, register_member


def _create_meeting(client: FlaskClient, title: str) -> None:
    """Creates one meeting through the browser form."""

    client.post(
        "/meetings/new",
        data={
            "title": title,
            "description": "Issue route test",
            "scheduled_start": "2027-01-03T10:00",
            "location": "Room A",
            "duration_minutes": "30",
        },
    )


class IssueRouteTests(unittest.TestCase):
    """Checks issue browser routes and permission failures."""

    def test_issue_access_and_action_permission_routes(self) -> None:
        """Checks issue access, join approval, edits, conclusions, and deletion."""

        print("[test_issue_routes] access and action permissions")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_test_app(data_directory)
            owner_client: FlaskClient = app.test_client()
            register_member(owner_client, "owner")
            _create_meeting(owner_client, "Issue Permission Meeting")
            services: AppServices = app.extensions["services"]
            owner: Member = services.auth.find_by_username("owner")
            meeting: Meeting = services.meetings.list_for_member(owner.id)[0]
            root_id: str = meeting.root_issue_id

            outsider_client: FlaskClient = app.test_client()
            register_member(outsider_client, "outsider")
            self.assertEqual(outsider_client.get(f"/issues/{root_id}").status_code, 403)
            member_client: FlaskClient = app.test_client()
            register_member(member_client, "member")
            member: Member = services.auth.find_by_username("member")
            services.meetings.add_member(owner.id, meeting.id, member.id)
            access: Response = member_client.get(f"/issues/{root_id}")
            self.assertEqual(access.status_code, 302)
            self.assertIn(f"/issues/{root_id}/join", access.headers["Location"])
            member_client.post(f"/issues/{root_id}/join-requests")
            request_id: str = services.issues.list_join_requests(owner.id, root_id)[
                0
            ].id
            member_client.post(f"/issues/{root_id}/join-requests/{request_id}/approve")
            approved: Response = owner_client.post(
                f"/issues/{root_id}/join-requests/{request_id}/approve",
                follow_redirects=True,
            )
            self.assertEqual(approved.status_code, 200)

            denied_edit: Response = member_client.post(
                f"/issues/{root_id}/edit",
                data={"title": "Changed", "description": "No permission"},
                follow_redirects=True,
            )
            self.assertIn(
                "缺少执行此操作所需的权限", denied_edit.get_data(as_text=True)
            )
            self.assertEqual(
                services.issues.get(owner.id, root_id).title, "Issue Permission Meeting"
            )
            denied_sub_issue: Response = member_client.post(
                f"/issues/{root_id}/sub-issues",
                data={"title": "Blocked", "description": "No permission"},
                follow_redirects=True,
            )
            self.assertIn(
                "缺少执行此操作所需的权限",
                denied_sub_issue.get_data(as_text=True),
            )
            denied_conclusion: Response = member_client.post(
                f"/issues/{root_id}/conclusions",
                data={"text": "Member conclusion"},
                follow_redirects=True,
            )
            self.assertIn(
                "只有议题创建者可以执行此操作",
                denied_conclusion.get_data(as_text=True),
            )

            created: Response = owner_client.post(
                f"/issues/{root_id}/sub-issues",
                data={"title": "Route Child", "description": "Child"},
            )
            self.assertEqual(created.status_code, 302)
            child_id: str = created.headers["Location"].rstrip("/").rsplit("/", 1)[-1]
            denied_delete: Response = member_client.post(
                f"/issues/{child_id}/delete", follow_redirects=True
            )
            self.assertIn(
                "只有议题创建者或会议创建者可以删除议题",
                denied_delete.get_data(as_text=True),
            )
            root_delete: Response = owner_client.post(
                f"/issues/{root_id}/delete", follow_redirects=True
            )
            self.assertIn("不能单独删除根议题", root_delete.get_data(as_text=True))
            child_delete: Response = owner_client.post(
                f"/issues/{child_id}/delete", follow_redirects=True
            )
            self.assertIn("议题及其子议题已删除", child_delete.get_data(as_text=True))
            self.assertIsNone(CsvStorage(data_directory).issues.get(child_id))

    def test_attachment_and_poll_route_security(self) -> None:
        """Checks attachment access, download headers, poll actions, and cleanup."""

        print("[test_issue_routes] attachment and poll security")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_test_app(data_directory)
            owner_client: FlaskClient = app.test_client()
            register_member(owner_client, "owner")
            _create_meeting(owner_client, "Attachment Route Meeting")
            services: AppServices = app.extensions["services"]
            owner: Member = services.auth.find_by_username("owner")
            meeting: Meeting = services.meetings.list_for_member(owner.id)[0]
            root_id: str = meeting.root_issue_id
            member_client: FlaskClient = app.test_client()
            register_member(member_client, "member")
            member: Member = services.auth.find_by_username("member")
            services.meetings.add_member(owner.id, meeting.id, member.id)
            services.issues.add_member(owner.id, root_id, member.id)

            uploaded: Response = owner_client.post(
                f"/issues/{root_id}/comments",
                data={
                    "comment_type": "data_supplement",
                    "text": "Route upload",
                    "attachments": [
                        (BytesIO(b"plain-text"), "route.txt", "text/plain"),
                        (BytesIO(b"image"), "route.png", "image/png"),
                    ],
                },
                content_type="multipart/form-data",
                follow_redirects=True,
            )
            self.assertIn("Route upload", uploaded.get_data(as_text=True))
            stored: list[Attachment] = CsvStorage(data_directory).attachments.list()
            self.assertEqual(len(stored), 2)
            attachment_id: str = stored[0].id
            path: str = f"/issues/{root_id}/attachments/{attachment_id}"
            self.assertEqual(app.test_client().get(path).status_code, 401)
            outsider_client: FlaskClient = app.test_client()
            register_member(outsider_client, "outside")
            self.assertEqual(outsider_client.get(path).status_code, 403)
            member_view: Response = member_client.get(path)
            self.assertEqual(member_view.status_code, 200)
            member_view.close()
            download: Response = owner_client.get(path + "?download=1")
            self.assertEqual(download.status_code, 200)
            self.assertIn("attachment", download.headers["Content-Disposition"])
            download.close()
            missing: Response = owner_client.get(
                f"/issues/{root_id}/attachments/missing"
            )
            self.assertEqual(missing.status_code, 404)

            services.issues.add_member(
                owner.id,
                root_id,
                member.id,
                {
                    IssuePermission.VIEW,
                    IssuePermission.COMMENT,
                    IssuePermission.VOTE,
                    IssuePermission.MANAGE_POLLS,
                },
            )
            poll_created: Response = member_client.post(
                f"/issues/{root_id}/polls",
                data={"question": "Route poll?", "options": "Yes\nNo"},
                follow_redirects=True,
            )
            self.assertIn("投票已创建", poll_created.get_data(as_text=True))
            poll: Poll = services.polls.list_for_issue(owner.id, root_id)[0]
            voted: Response = member_client.post(
                f"/issues/{root_id}/polls/{poll.id}/vote",
                data={"option_id": "option_1"},
                follow_redirects=True,
            )
            self.assertIn("投票已记录", voted.get_data(as_text=True))
            denied_poll: Response = member_client.post(
                f"/issues/{root_id}/polls/{poll.id}/delete",
                follow_redirects=True,
            )
            self.assertIn(
                "只有议题创建者可以执行此操作", denied_poll.get_data(as_text=True)
            )
            owner_comment_id: str = services.comments.list_for_issue(owner.id, root_id)[
                0
            ].id
            denied_message: Response = member_client.post(
                f"/issues/{root_id}/comments/{owner_comment_id}/delete",
                follow_redirects=True,
            )
            self.assertIn(
                "只有议题创建者可以执行此操作", denied_message.get_data(as_text=True)
            )
            deleted_poll: Response = owner_client.post(
                f"/issues/{root_id}/polls/{poll.id}/delete",
                follow_redirects=True,
            )
            self.assertIn("投票已删除", deleted_poll.get_data(as_text=True))
            deleted_message: Response = owner_client.post(
                f"/issues/{root_id}/comments/{owner_comment_id}/delete",
                follow_redirects=True,
            )
            self.assertIn("消息已删除", deleted_message.get_data(as_text=True))
            self.assertEqual(services.attachments.list_for_issue(owner.id, root_id), [])
            file_folder: Path = Path(data_directory) / "attachments" / root_id
            self.assertEqual(list(file_folder.iterdir()), [])
