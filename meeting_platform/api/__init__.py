# Features: Exposes the Flask web application factory.

"""Flask web interface package."""

from meeting_platform.api.app import create_app

__all__: list[str] = ["create_app"]
