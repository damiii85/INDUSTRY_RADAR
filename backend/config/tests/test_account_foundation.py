"""Validate account schema and auth configuration without touching live data."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.migrations.loader import MigrationLoader
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from accounts.models import AccountProfile, MemberCompanyProfile, SocialAccount


class AccountFoundationTests(unittest.TestCase):
    def test_new_migration_preserves_user_and_matches_models(self):
        loader = MigrationLoader(None)
        self.assertFalse(loader.detect_conflicts())
        registry = loader.project_state().apps
        for model in (AccountProfile, MemberCompanyProfile, SocialAccount):
            migrated = registry.get_model("accounts", model.__name__)
            self.assertEqual(
                {f.column for f in model._meta.local_fields},
                {f.column for f in migrated._meta.local_fields},
            )
            self.assertEqual(model._meta.get_field("user").remote_field.model._meta.label, "auth.User")
        self.assertIn(("companies", "0001_initial"), loader.graph.forwards_plan(("accounts", "0001_initial")))

    def test_minimal_company_fields_and_industry_choices(self):
        industry = MemberCompanyProfile._meta.get_field("industry")
        for value in ("software", "other", "unknown"):
            self.assertEqual(industry.clean(value, None), value)
        for value in ("", "invented"):
            with self.assertRaises(ValidationError):
                industry.clean(value, None)
        description = MemberCompanyProfile._meta.get_field("business_description")
        for value in ("short", "x" * 1001):
            with self.assertRaises(ValidationError):
                description.clean(value, None)
        self.assertTrue(MemberCompanyProfile._meta.get_field("company").null)
        self.assertTrue(MemberCompanyProfile._meta.get_field("interests").blank)

    def test_auth_defaults_block_anonymous_requests(self):
        response = APIView.as_view()(APIRequestFactory().get("/api/private/"))
        self.assertEqual(response.status_code, 401)
        self.assertTrue(response["WWW-Authenticate"].startswith("Bearer"))
        self.assertTrue(settings.SIMPLE_JWT["ROTATE_REFRESH_TOKENS"])
        self.assertTrue(settings.SIMPLE_JWT["BLACKLIST_AFTER_ROTATION"])
        self.assertIn("rest_framework_simplejwt.token_blacklist", settings.INSTALLED_APPS)

    def test_nickname_and_social_identity_constraints(self):
        with self.assertRaises(ValidationError):
            AccountProfile._meta.get_field("nickname").clean("a", None)
        constraints = {c.name for c in SocialAccount._meta.constraints}
        self.assertIn("unique_social_provider_subject", constraints)
