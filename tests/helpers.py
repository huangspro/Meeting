# Features: Provides shared Flask test application setup helpers.

"""Shared test helpers."""

from flask import Flask, Response
from flask.testing import FlaskClient

from meeting_platform.api.app import create_app
from tests.fakes import RecordingEmailSender


def create_test_app(data_directory: str, registration_mode: int = 1) -> Flask:
    """Creates an app with a fake email sender."""

    return create_app(
        {
            "DATA_DIR": data_directory,
            "SECRET_KEY": "test",
            "EMAIL_SENDER": RecordingEmailSender(),
            "REGISTRATION_MODE": registration_mode,
        }
    )


def register_member(
    client: FlaskClient,
    username: str,
    password: str = "password123",
) -> Response:
    """Registers and verifies one member in mode one."""

    response: Response = client.post(
        "/register",
        data={
            "username": username,
            "display_name": username.title(),
            "email": f"{username}@example.com",
            "password": password,
        },
    )
    if (
        response.status_code != 302
        or "/register/verify" not in response.headers["Location"]
    ):
        return response
    sender: RecordingEmailSender = client.application.extensions["email_sender"]
    return client.post("/register/verify", data={"code": sender.last_code()})
