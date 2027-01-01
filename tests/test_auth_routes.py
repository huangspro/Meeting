# Features: Tests authentication, OTP, and password browser routes.

"""Authentication route tests."""

import unittest
from tempfile import TemporaryDirectory

from flask import Flask, Response
from flask.testing import FlaskClient

from tests.fakes import RecordingEmailSender
from tests.helpers import create_test_app, register_member


class AuthenticationRouteTests(unittest.TestCase):
    """Checks public authentication routes and error responses."""

    def test_anonymous_access_and_registration_mode_fallback(self) -> None:
        """Checks protected redirects, route responses, and invalid mode fallback."""

        print("[test_auth_routes] anonymous access and mode fallback")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_test_app(data_directory, registration_mode=99)
            self.assertEqual(app.config["REGISTRATION_MODE"], 1)
            client: FlaskClient = app.test_client()
            for path in ("/", "/meetings/new", "/account/password"):
                response: Response = client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])
            for path in ("/login", "/register", "/forgot-password"):
                self.assertEqual(client.get(path).status_code, 200)
            self.assertEqual(client.get("/api/meetings").status_code, 404)
            self.assertEqual(client.get("/meetings/missing/archive").status_code, 401)
            self.assertEqual(
                client.post("/issues/missing/comments", data={}).status_code,
                401,
            )
            invalid: Response = client.post(
                "/register",
                data={
                    "username": "alice",
                    "display_name": "Alice",
                    "email": "invalid-email",
                    "password": "password123",
                },
            )
            self.assertEqual(invalid.status_code, 400)
            sender: RecordingEmailSender = app.extensions["email_sender"]
            self.assertEqual(sender.messages, [])
            register_page: Response = client.get("/register")
            self.assertIn("6 位验证码", register_page.get_data(as_text=True))

    def test_password_route_error_cases(self) -> None:
        """Checks password change and reset validation routes."""

        print("[test_auth_routes] password validation")
        with TemporaryDirectory() as data_directory:
            app: Flask = create_test_app(data_directory)
            client: FlaskClient = app.test_client()
            self.assertEqual(register_member(client, "alice").status_code, 302)
            mismatch: Response = client.post(
                "/account/password",
                data={
                    "current_password": "password123",
                    "new_password": "newpassword123",
                    "confirm_password": "different123",
                },
            )
            self.assertEqual(mismatch.status_code, 400)
            self.assertIn("不一致", mismatch.get_data(as_text=True))
            short: Response = client.post(
                "/account/password",
                data={
                    "current_password": "password123",
                    "new_password": "short",
                    "confirm_password": "short",
                },
            )
            self.assertEqual(short.status_code, 400)
            self.assertIn("至少需要 8 个字符", short.get_data(as_text=True))

            changed: Response = client.post(
                "/account/password",
                data={
                    "current_password": "password123",
                    "new_password": "changed123",
                    "confirm_password": "changed123",
                },
            )
            self.assertEqual(changed.status_code, 302)
            client.post("/logout")
            self.assertEqual(
                client.post(
                    "/login",
                    data={"username": "alice", "password": "password123"},
                ).status_code,
                401,
            )
            self.assertEqual(
                client.post(
                    "/login",
                    data={"username": "alice", "password": "changed123"},
                ).status_code,
                302,
            )
            client.post("/logout")
            unknown: Response = client.post(
                "/forgot-password", data={"email": "missing@example.com"}
            )
            self.assertEqual(unknown.status_code, 400)
            self.assertIn("未找到该邮箱", unknown.get_data(as_text=True))
            requested: Response = client.post(
                "/forgot-password", data={"email": "alice@example.com"}
            )
            self.assertEqual(requested.status_code, 302)
            too_soon: Response = client.post(
                "/reset-password/resend", follow_redirects=True
            )
            self.assertEqual(too_soon.status_code, 200)
            self.assertIn("1 分钟", too_soon.get_data(as_text=True))
            sender: RecordingEmailSender = app.extensions["email_sender"]
            wrong: Response = client.post(
                "/reset-password",
                data={
                    "code": "000000" if sender.last_code() != "000000" else "111111",
                    "new_password": "reset12345",
                    "confirm_password": "reset12345",
                },
            )
            self.assertEqual(wrong.status_code, 400)
            self.assertIn("验证码错误", wrong.get_data(as_text=True))
            reset: Response = client.post(
                "/reset-password",
                data={
                    "code": sender.last_code(),
                    "new_password": "reset12345",
                    "confirm_password": "reset12345",
                },
            )
            self.assertEqual(reset.status_code, 302)
            login: Response = client.post(
                "/login",
                data={"username": "alice", "password": "reset12345"},
            )
            self.assertEqual(login.status_code, 302)
