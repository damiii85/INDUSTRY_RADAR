"""Load production settings in isolated processes, without local keys or DB access."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


BACKEND = Path(__file__).resolve().parents[2]
PROBE = """
import json
import config.settings_deploy as s
print(json.dumps({
    'debug': s.DEBUG,
    'hosts': s.ALLOWED_HOSTS,
    'origins': s.CSRF_TRUSTED_ORIGINS,
    'secure': [s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE,
               s.JWT_REFRESH_COOKIE_SECURE, s.SECURE_SSL_REDIRECT],
    'ai_limits': s.AI_DAILY_LIMITS_ENABLED,
    'sslmode': s.DATABASES['default']['OPTIONS']['sslmode'],
    'authentication': s.REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES'],
    'frame_protection': 'django.middleware.clickjacking.XFrameOptionsMiddleware' in s.MIDDLEWARE,
}))
"""


class DeploySettingsTests(unittest.TestCase):
    def probe(self, **overrides):
        env = {key: value for key, value in os.environ.items()
               if key.upper() in {'PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP'}}
        env.update({
            'PYTHON_DOTENV_DISABLED': '1', 'DJANGO_SECRET_KEY': 'test-only-secret',
            'DB_NAME': 'test_db', 'DB_USER': 'test_user', 'DB_PASSWORD': 'test-only',
            'DJANGO_DEPLOY_HOST': 'radar.example.test',
            **overrides,
        })
        return subprocess.run(
            [sys.executable, '-c', PROBE], cwd=BACKEND, env=env,
            capture_output=True, text=True, check=False,
        )

    def test_https_cookies_origin_and_current_auth(self):
        result = self.probe(DJANGO_DEBUG='True', AI_DAILY_LIMITS_ENABLED='false')
        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(result.stdout)
        self.assertFalse(settings['debug'])
        self.assertEqual(settings['hosts'], ['radar.example.test'])
        self.assertEqual(settings['origins'], ['https://radar.example.test'])
        self.assertTrue(all(settings['secure']))
        self.assertTrue(settings['ai_limits'])
        self.assertTrue(settings['frame_protection'])
        self.assertEqual(settings['sslmode'], 'require')
        self.assertEqual(settings['authentication'], [
            'accounts.authentication.ConsentJWTAuthentication',
        ])

    def test_wildcard_and_url_hosts_fail_closed(self):
        for host in ('', '*', 'https://radar.example.test', 'radar.example.test:8000'):
            with self.subTest(host=host):
                self.assertNotEqual(self.probe(DJANGO_DEPLOY_HOST=host).returncode, 0)

    def test_local_or_partial_social_config_fails(self):
        for provider in ('GOOGLE', 'KAKAO'):
            with self.subTest(provider=provider):
                result = self.probe(**{f'{provider}_CLIENT_ID': 'test-id'})
                self.assertNotEqual(result.returncode, 0)
                result = self.probe(**{
                    f'{provider}_CLIENT_ID': 'test-id',
                    f'{provider}_CLIENT_SECRET': 'test-secret',
                    f'{provider}_REDIRECT_URI': 'http://localhost:5173/callback/',
                })
                self.assertNotEqual(result.returncode, 0)

    def test_matching_https_social_callback_loads(self):
        result = self.probe(
            GOOGLE_CLIENT_ID='test-id', GOOGLE_CLIENT_SECRET='test-secret',
            GOOGLE_REDIRECT_URI='https://radar.example.test/api/accounts/google/callback/',
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_separate_frontend_origin_and_social_callback(self):
        result = self.probe(
            DJANGO_FRONTEND_HOST='radar-demo.vercel.app',
            GOOGLE_CLIENT_ID='test-id', GOOGLE_CLIENT_SECRET='test-secret',
            GOOGLE_REDIRECT_URI='https://radar-demo.vercel.app/api/accounts/google/callback/',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(result.stdout)
        self.assertEqual(settings['hosts'], ['radar.example.test'])
        self.assertEqual(settings['origins'], [
            'https://radar.example.test', 'https://radar-demo.vercel.app',
        ])

    def test_split_frontend_rejects_backend_callback_and_wildcard(self):
        result = self.probe(
            DJANGO_FRONTEND_HOST='radar-demo.vercel.app',
            GOOGLE_CLIENT_ID='test-id', GOOGLE_CLIENT_SECRET='test-secret',
            GOOGLE_REDIRECT_URI='https://radar.example.test/api/accounts/google/callback/',
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertNotEqual(self.probe(DJANGO_FRONTEND_HOST='*.vercel.app').returncode, 0)
