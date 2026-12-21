"""Isolated collector tests. Vector search itself requires PostgreSQL tests."""
from .settings import *  # noqa: F403

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
MIGRATION_MODULES = {
    'companies': None, 'industry_radar': None, 'accounts': None, 'benchmark': None,
}
