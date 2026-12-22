"""HTTPS deployment behind a trusted proxy; local development stays unchanged."""

import re

from .settings import *  # noqa: F403


def deployment_hostname(name, default=""):
    value = os.environ.get(name, "").strip().lower() or default
    if not value or len(value) > 253 or not re.fullmatch(
        r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        r"(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+", value,
    ):
        raise ImproperlyConfigured(f"Set {name} to the HTTPS hostname without a port")
    return value


DEBUG = False
host = deployment_hostname("DJANGO_DEPLOY_HOST")
frontend_host = deployment_hostname("DJANGO_FRONTEND_HOST", host)
ALLOWED_HOSTS = [host]
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys([
    f"https://{host}", f"https://{frontend_host}",
]))
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
JWT_REFRESH_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

database_sslmode = os.environ.get("DB_SSLMODE", "require")
if database_sslmode not in {"require", "verify-ca", "verify-full", "disable"}:
    raise ImproperlyConfigured("Set a supported DB_SSLMODE")
DATABASES["default"]["OPTIONS"]["sslmode"] = database_sslmode
ROOT_URLCONF = "config.urls_deploy"
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
MIDDLEWARE.append("django.middleware.clickjacking.XFrameOptionsMiddleware")
X_FRAME_OPTIONS = "DENY"
WHITENOISE_ROOT = BASE_DIR.parent / "frontend" / "dist"
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR.parent / "staticfiles"

# Enable limits by default in a public demo; API usage may still consume GMS quota.
AI_DAILY_LIMITS_ENABLED = os.getenv(
    'AI_DAILY_LIMITS_ENABLED', 'true'
).lower() in {'true', '1', 'yes'}

# Do not accidentally enable OAuth with a development callback URL.
for provider in ("GOOGLE", "KAKAO"):
    configured = [globals()[f"{provider}_{suffix}"] for suffix in (
        "CLIENT_ID", "CLIENT_SECRET", "REDIRECT_URI",
    )]
    if any(configured) and (
        not all(configured)
        or configured[2] != f"https://{frontend_host}/api/accounts/{provider.lower()}/callback/"
    ):
        raise ImproperlyConfigured(f"Set all {provider} settings with the deployment HTTPS callback")
