"""Validate configuration without connecting to a database."""

import os
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured


SETTINGS_PATH = Path(__file__).resolve().parents[1] / "settings.py"


class SettingsTests(unittest.TestCase):
    def load_settings(self, values):
        # Isolate tests from the developer's real .env and shell variables.
        with patch.dict(os.environ, values, clear=True):
            with patch("dotenv.load_dotenv"):
                return runpy.run_path(str(SETTINGS_PATH))

    def valid_env(self):
        return {
            "DJANGO_SECRET_KEY": "test-only-secret",
            "DB_NAME": "test_db",
            "DB_USER": "test_user",
            "DB_PASSWORD": "test-only-password",
        }

    def test_postgres_connection_and_default_host(self):
        settings = self.load_settings(self.valid_env())
        db = settings["DATABASES"]["default"]
        self.assertEqual(db["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(db["NAME"], "test_db")
        self.assertEqual(db["HOST"], "127.0.0.1")
        self.assertFalse(settings["DEBUG"])

    def test_debug_values(self):
        for value, expected in [("True", True), ("1", True), ("False", False)]:
            with self.subTest(value=value):
                env = self.valid_env() | {"DJANGO_DEBUG": value}
                self.assertEqual(self.load_settings(env)["DEBUG"], expected)

    def test_missing_or_placeholder_secrets_fail_without_echoing_values(self):
        for name in ("DJANGO_SECRET_KEY", "DB_PASSWORD", "DB_NAME", "DB_USER"):
            for value in ("", "change-me"):
                with self.subTest(name=name, value=value):
                    env = self.valid_env() | {name: value}
                    with self.assertRaisesRegex(ImproperlyConfigured, name):
                        self.load_settings(env)
