# Features: Tests meeting search, request, member, archive, and delete routes.

"""Meeting route tests."""

import unittest
from tempfile import TemporaryDirectory

from flask import Flask, Response
from flask.testing import FlaskClient

from meeting_platform.api.services import AppServices
from meeting_platform.domain.entities import Meeting, MeetingJoinRequest, Member
from tests.helpers import create_test_app, register_member


def _create_meeting(client: FlaskClient, title: str) -> Response:
    """Creates one meeting through its browser form."""

    return client.post(
        "/meetings/new",
        data={
            "title": title,
            "description": "Route test meeting",
            "scheduled_start": "2027-01-03T10:00",
            "location": "Room A",
            "duration_minutes": "30",
        },
    )


class MeetingRouteTests(unittest.TestCase):
    """Checks meeting browser routes and permission responses."""

    def test_meeting_search_and_request_routes(self) -> None:
        """Checks search, duplicate requests, approval, rejection, and archive errors."""

        print("[test_meeting_routes] search and requests")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_test_app(data_directory)
            owner_client: FlaskClient = app.test_client()
            register_member(owner_client, "owner")
            self.assertEqual(
                _create_meeting(owner_client, "Route Meeting").status_code, 302
            )
            services: AppServices = app.extensions["services"]
            owner: Member = services.auth.find_by_username("owner")
            meeting: Meeting = services.meetings.list_for_member(owner.id)[0]

            member_client: FlaskClient = app.test_client()
            register_member(member_client, "member")
            member: Member = services.auth.find_by_username("member")
            missing_search: Response = member_client.get("/?q=no-such-meeting")
            self.assertIn("未找到会议", missing_search.get_data(as_text=True))
            id_search: Response = member_client.get(f"/?q={meeting.id}")
            self.assertIn("Route Meeting", id_search.get_data(as_text=True))
            self.assertIn("申请进入会议", id_search.get_data(as_text=True))

            first: Response = member_client.post(
                f"/meetings/{meeting.id}/join-requests", follow_redirects=True
            )
            self.assertIn("会议申请已提交", first.get_data(as_text=True))
            duplicate: Response = member_client.post(
                f"/meetings/{meeting.id}/join-requests", follow_redirects=True
            )
            self.assertIn("已提交过会议申请", duplicate.get_data(as_text=True))
            request_record: MeetingJoinRequest = services.meetings.latest_request(
                member.id, meeting.id
            )
            self.assertEqual(
                member_client.get(f"/meetings/{meeting.id}/archive").status_code,
                403,
            )
            denied_delete: Response = member_client.post(
                f"/meetings/{meeting.id}/delete", follow_redirects=True
            )
            self.assertIn("只有会议创建者", denied_delete.get_data(as_text=True))
            approved: Response = owner_client.post(
                f"/meetings/{meeting.id}/join-requests/{request_record.id}/approve",
                follow_redirects=True,
            )
            self.assertIn("已同意会议申请", approved.get_data(as_text=True))
            self.assertIn(
                member.id, services.meetings.get(owner.id, meeting.id).member_ids
            )

            reject_client: FlaskClient = app.test_client()
            register_member(reject_client, "rejectee")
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
                rejectee.id, services.meetings.get(owner.id, meeting.id).member_ids
            )
            missing_archive: Response = owner_client.get("/meetings/missing/archive")
            self.assertEqual(missing_archive.status_code, 404)

    def test_meeting_owner_member_and_delete_routes(self) -> None:
        """Checks batch member errors, owner controls, and missing archive lookups."""

        print("[test_meeting_routes] member and delete controls")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_test_app(data_directory)
            owner_client: FlaskClient = app.test_client()
            register_member(owner_client, "owner")
            _create_meeting(owner_client, "Owner Route Meeting")
            services: AppServices = app.extensions["services"]
            owner: Member = services.auth.find_by_username("owner")
            meeting: Meeting = services.meetings.list_for_member(owner.id)[0]
            owner_home: Response = owner_client.get("/")
            owner_html: str = owner_home.get_data(as_text=True)
            self.assertIn(f"/meetings/{meeting.id}/archive", owner_html)
            self.assertIn(f"/meetings/{meeting.id}/delete", owner_html)

            empty_batch: Response = owner_client.post(
                f"/meetings/{meeting.id}/members/batch",
                data={"usernames": "  ,  "},
                follow_redirects=True,
            )
            self.assertIn("请输入至少一个用户名", empty_batch.get_data(as_text=True))
            batch: Response = owner_client.post(
                f"/meetings/{meeting.id}/members/batch",
                data={"usernames": "owner, missing-user"},
                follow_redirects=True,
            )
            batch_html: str = batch.get_data(as_text=True)
            self.assertIn("已在会议中：owner", batch_html)
            self.assertIn("未找到：missing-user", batch_html)
            unknown_request: Response = owner_client.post(
                f"/meetings/{meeting.id}/join-requests/missing/approve",
                follow_redirects=True,
            )
            self.assertIn(
                "未在该会议中找到加入申请",
                unknown_request.get_data(as_text=True),
            )
            deleted: Response = owner_client.post(
                f"/meetings/{meeting.id}/delete", follow_redirects=True
            )
            self.assertIn("会议已删除", deleted.get_data(as_text=True))
            self.assertEqual(services.meetings.list_for_member(owner.id), [])
