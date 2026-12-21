"""Isolated auth integration tests; never connect to the development DB."""
from .settings import *  # noqa: F403

ROOT_URLCONF = 'config.urls_auth_test'

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "rest_framework", "rest_framework_simplejwt.token_blacklist", "companies", "accounts",
]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
ALLOWED_HOSTS = ["testserver", "localhost"]
CSRF_COOKIE_SECURE = False
JWT_REFRESH_COOKIE_SECURE = False
