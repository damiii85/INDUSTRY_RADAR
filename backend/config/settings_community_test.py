"""Run community integration tests against isolated SQLite."""
from .settings_collection_test import *  # noqa: F403

ALLOWED_HOSTS = ["testserver", "localhost"]
