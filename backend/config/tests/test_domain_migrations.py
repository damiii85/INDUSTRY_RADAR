"""Check the domain migration state without creating or modifying a database."""

import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.apps import apps
from django.db.migrations.loader import MigrationLoader


class DomainMigrationTests(unittest.TestCase):
    def test_erd_fields_match_models_and_migration_state(self):
        root = Path(__file__).resolve().parents[3]
        dbml = (root / "docs/ERD.dbml").read_text(encoding="utf-8")
        loader = MigrationLoader(None)
        self.assertFalse(loader.detect_conflicts())
        state_apps = loader.project_state().apps
        count = 0
        for table, block in re.findall(
            r"^Table (\w+) \{\n(.*?)^\}", dbml, re.M | re.S
        ):
            if not table.startswith(("companies_", "industry_radar_")):
                continue
            app = "companies" if table.startswith("companies_") else "industry_radar"
            name = table.removeprefix(app + "_")
            expected = set(re.findall(r'^  "?(\w+)"? [\w()]+ \[', block, re.M))
            for registry in (apps, state_apps):
                model = registry.get_model(app, name)
                self.assertEqual(
                    {field.column for field in model._meta.local_fields},
                    expected,
                    table,
                )
            count += 1
        self.assertEqual(count, 9)

    def test_vector_extension_precedes_domain_tables(self):
        loader = MigrationLoader(None)
        plan = loader.graph.forwards_plan(("industry_radar", "0002_initial"))
        self.assertLess(
            plan.index(("industry_radar", "0001_enable_vector")),
            plan.index(("industry_radar", "0002_initial")),
        )
        self.assertIn(("companies", "0001_initial"), plan)
        self.assertTrue(any(app == "auth" for app, name in plan))
