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
        app_labels = {"accounts", "benchmark", "companies", "industry_radar"}
        table_prefixes = tuple(f"{label}_" for label in app_labels)
        models = {
            model._meta.db_table: model
            for model in apps.get_models()
            if model._meta.app_label in app_labels
        }
        documented = set()
        for table, block in re.findall(
            r"^Table (\w+) \{\n(.*?)^\}", dbml, re.M | re.S
        ):
            if not table.startswith(table_prefixes):
                continue
            documented.add(table)
            self.assertIn(table, models)
            model = models[table]
            migrated = state_apps.get_model(model._meta.app_label, model._meta.model_name)
            expected = set(re.findall(r'^  "?(\w+)"? [\w(),]+ \[', block, re.M))
            for version in (model, migrated):
                with self.subTest(table=table, model=version):
                    self.assertEqual(
                        {field.column for field in version._meta.local_fields},
                        expected,
                    )
        self.assertEqual(documented, set(models))

    def test_vector_extension_precedes_domain_tables(self):
        loader = MigrationLoader(None)
        plan = loader.graph.forwards_plan(("industry_radar", "0002_initial"))
        self.assertLess(
            plan.index(("industry_radar", "0001_enable_vector")),
            plan.index(("industry_radar", "0002_initial")),
        )
        self.assertIn(("companies", "0001_initial"), plan)
        self.assertTrue(any(app == "auth" for app, name in plan))
