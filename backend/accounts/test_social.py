from datetime import timedelta
import logging
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .models import AccountProfile, MemberConsent, SocialAccount, SocialLoginAttempt
from .test_consent import consent_payload
from .policies import policy_document, save_consent
from .social_services import COOKIE_NAME, SocialLoginError, exchange_identity, provider_json


@override_settings(
    DEBUG=True, GOOGLE_CLIENT_ID='test-google-client', GOOGLE_CLIENT_SECRET='test-google-secret',
    GOOGLE_REDIRECT_URI='http://localhost:5173/api/accounts/google/callback/',
    KAKAO_CLIENT_ID='test-kakao-client', KAKAO_CLIENT_SECRET='test-kakao-secret',
    KAKAO_REDIRECT_URI='http://localhost:5173/api/accounts/kakao/callback/',
)
class SocialLoginTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def start(self, provider='google', next='/companies'):
        response = self.client.post(f'/api/accounts/social/{provider}/start/', {'next': next, **consent_payload()}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        params = parse_qs(urlsplit(response.data['authorization_url']).query)
        self.assertNotIn('client_secret', params)
        self.assertTrue(response.cookies[COOKIE_NAME]['httponly'])
        return params['state'][0]

    def callback(self, state, provider='google', **extra):
        return self.client.get(f'/api/accounts/{provider}/callback/', {'state': state, 'code': 'test-code', **extra})

    def login_only(self):
        result = self.client.post('/api/accounts/social/google/start/', {'login_only': True}, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        return parse_qs(urlsplit(result.data['authorization_url']).query)['state'][0]

    def test_returning_login_does_not_require_or_rewrite_consent(self):
        user = get_user_model().objects.create_user(username='returning-social')
        SocialAccount.objects.create(user=user, provider='google', provider_subject='returning-id')
        record = save_consent(user, policy_document(), 'google')
        state = self.login_only()
        with patch('accounts.social_views.exchange_identity', return_value=('returning-id', '')):
            self.assertEqual(self.callback(state).url, '/companies')
        self.assertEqual(MemberConsent.objects.get().accepted_at, record.accepted_at)
        self.assertEqual(MemberConsent.objects.count(), 1)

    def test_new_social_login_redirects_to_signup_without_creating_member(self):
        state = self.login_only()
        with patch('accounts.social_views.exchange_identity', return_value=('new-social-id', '')):
            response = self.callback(state)
        self.assertEqual(response.url, '/signup?social_signup=1')
        self.assertFalse(SocialAccount.objects.exists())
        self.assertFalse(MemberConsent.objects.exists())
        self.assertNotIn(settings.JWT_REFRESH_COOKIE_NAME, response.cookies)

    def test_existing_member_without_consent_can_log_in_but_needs_consent(self):
        user = get_user_model().objects.create_user(username='legacy-social')
        SocialAccount.objects.create(user=user, provider='google', provider_subject='legacy-id')
        state = self.login_only()
        with patch('accounts.social_views.exchange_identity', return_value=('legacy-id', '')):
            self.assertEqual(self.callback(state).url, '/companies')
        restored = self.client.post('/api/accounts/token/refresh/', {}, format='json')
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {restored.data['access']}")
        self.assertTrue(self.client.get('/api/accounts/me/').data['user']['requires_consent'])
        self.assertFalse(MemberConsent.objects.exists())

    def test_google_new_account_cookie_and_existing_jwt_refresh(self):
        state = self.start(next='/mypage')
        attempt = SocialLoginAttempt.objects.get()
        self.assertTrue(attempt.code_verifier)
        with patch('accounts.social_views.exchange_identity', return_value=('google-user-1', 'member@example.test')):
            response = self.callback(state)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/mypage')
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertEqual(response['Referrer-Policy'], 'no-referrer')
        user = SocialAccount.objects.get().user
        self.assertFalse(user.has_usable_password())
        self.assertTrue(AccountProfile.objects.filter(user=user).exists())
        self.assertEqual(MemberConsent.objects.get(user=user).source, 'google')
        cookie = response.cookies[settings.JWT_REFRESH_COOKIE_NAME]
        self.assertTrue(cookie['httponly'])
        self.assertNotIn(str(cookie.value), response.url)
        restored = self.client.post('/api/accounts/token/refresh/', {}, format='json')
        self.assertEqual(restored.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {restored.data['access']}")
        self.assertEqual(self.client.get('/api/accounts/me/').data['user']['id'], user.pk)
        attempt.refresh_from_db()
        self.assertTrue(attempt.consumed)
        self.assertEqual(attempt.code_verifier, '')

    def test_kakao_without_email_creates_account_and_reuses_it(self):
        for _ in range(2):
            state = self.start('kakao')
            with patch('accounts.social_views.exchange_identity', return_value=('123456', '')):
                self.assertEqual(self.callback(state, 'kakao').url, '/companies')
        self.assertEqual(SocialAccount.objects.count(), 1)
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertEqual(SocialAccount.objects.get().provider, 'kakao')

    def test_email_match_does_not_link_existing_password_account(self):
        existing = get_user_model().objects.create_user(username='existing', email='same@example.test')
        state = self.start()
        with patch('accounts.social_views.exchange_identity', return_value=('different-id', existing.email)):
            self.callback(state)
        self.assertNotEqual(SocialAccount.objects.get().user_id, existing.pk)

    def test_replay_and_missing_browser_cookie_are_rejected_before_provider_call(self):
        state = self.start()
        cookie = self.client.cookies[COOKIE_NAME].value
        with patch('accounts.social_views.exchange_identity', return_value=('unique-id', '')) as exchange:
            response = APIClient().get('/api/accounts/google/callback/', {'state': state, 'code': 'code'})
            self.assertIn('social_error', response.url)
            exchange.assert_not_called()
            self.callback(state)
            self.client.cookies[COOKIE_NAME] = cookie
            self.assertIn('social_error', self.callback(state).url)
            self.assertEqual(exchange.call_count, 1)

    def test_wrong_state_provider_expiry_and_unicode_state_do_not_exchange(self):
        for failure in ('state', 'provider', 'expired', 'unicode'):
            state = self.start()
            provider = 'google'
            if failure == 'state':
                state = 'wrong'
            elif failure == 'provider':
                provider = 'kakao'
            elif failure == 'unicode':
                state = '잘못된값'
            else:
                SocialLoginAttempt.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
            with patch('accounts.social_views.exchange_identity') as exchange:
                self.assertIn('social_error', self.callback(state, provider).url)
                exchange.assert_not_called()

    def test_cancelled_login_consumes_state_without_creating_account(self):
        state = self.start('kakao')
        with patch('accounts.social_views.exchange_identity') as exchange:
            response = self.callback(state, 'kakao', error='access_denied')
        self.assertEqual(response.url, '/login?social_error=cancelled')
        exchange.assert_not_called()
        self.assertTrue(SocialLoginAttempt.objects.get().consumed)
        self.assertFalse(SocialAccount.objects.exists())
        self.assertFalse(MemberConsent.objects.exists())

    def test_policy_change_during_social_login_does_not_create_account(self):
        state = self.start()
        with override_settings(PRIVACY_CONTACT_EMAIL='changed@example.test'):
            with patch('accounts.social_views.exchange_identity') as exchange:
                self.assertIn('social_error', self.callback(state).url)
                exchange.assert_not_called()
        self.assertFalse(SocialAccount.objects.exists())
        self.assertFalse(MemberConsent.objects.exists())

    def test_disabled_user_does_not_receive_refresh_cookie(self):
        user = get_user_model().objects.create_user(username='inactive', is_active=False)
        SocialAccount.objects.create(user=user, provider='google', provider_subject='inactive-id')
        state = self.start()
        with patch('accounts.social_views.exchange_identity', return_value=('inactive-id', '')):
            response = self.callback(state)
        self.assertNotIn(settings.JWT_REFRESH_COOKIE_NAME, response.cookies)
        self.assertIn('social_error', response.url)

    def test_config_is_public_but_secrets_are_not_exposed(self):
        with override_settings(KAKAO_CLIENT_SECRET=''):
            result = self.client.get('/api/accounts/social/providers/')
            self.assertEqual(result.data, {'providers': {'google': True, 'kakao': False}})
            failed = self.client.post('/api/accounts/social/kakao/start/', consent_payload(), format='json')
            self.assertEqual(failed.status_code, 503)
        self.assertEqual(SocialLoginAttempt.objects.count(), 0)

    def test_start_requires_csrf_and_rejects_external_redirects(self):
        strict = APIClient(enforce_csrf_checks=True)
        self.assertEqual(strict.post('/api/accounts/social/google/start/', {}, format='json').status_code, 403)
        csrf = strict.get('/api/accounts/csrf/').data['csrf_token']
        self.assertEqual(strict.post('/api/accounts/social/google/start/', consent_payload(), format='json',
                                     HTTP_X_CSRFTOKEN=csrf).status_code, 200)
        for next in ('https://evil.test', '//evil.test', '/\\evil.test', '/companies?next=https://evil.test'):
            result = self.client.post('/api/accounts/social/google/start/', {'next': next, **consent_payload()}, format='json')
            self.assertEqual(result.status_code, 400)

    def test_production_login_cookie_is_secure(self):
        with override_settings(DEBUG=False):
            response = self.client.post('/api/accounts/social/google/start/', consent_payload(), format='json')
            self.assertTrue(response.cookies[COOKIE_NAME]['secure'])

    def test_provider_failure_does_not_expose_details_or_retry(self):
        state = self.start()
        with patch('accounts.social_views.exchange_identity', side_effect=SocialLoginError('provider-secret')) as exchange:
            result = self.callback(state)
        self.assertNotIn('provider-secret', result.url)
        self.assertEqual(exchange.call_count, 1)
        self.assertTrue(SocialLoginAttempt.objects.get().consumed)

    def test_google_pkce_and_validated_userinfo_subject(self):
        self.start()
        attempt = SocialLoginAttempt.objects.get()
        with patch('accounts.social_services.provider_json', side_effect=[
            {'access_token': 'temporary-token', 'token_type': 'Bearer'},
            {'sub': 'official-sub', 'email': 'unverified@example.test', 'email_verified': False},
        ]) as provider:
            self.assertEqual(exchange_identity('google', 'code', attempt), ('official-sub', ''))
            self.assertEqual(provider.call_args_list[0].kwargs['data']['code_verifier'], attempt.code_verifier)
            self.assertEqual(provider.call_args_list[1].kwargs['headers']['Authorization'], 'Bearer temporary-token')

    def test_kakao_subject_type_and_missing_tokens_are_rejected(self):
        self.start('kakao')
        attempt = SocialLoginAttempt.objects.get()
        for outputs in ([{'access_token': 'token', 'token_type': 'Bearer'}, {'id': True}],
                        [{'access_token': 'token', 'token_type': 123}],
                        [{'error': 'invalid_grant'}]):
            with patch('accounts.social_services.provider_json', side_effect=outputs):
                with self.assertRaises(SocialLoginError):
                    exchange_identity('kakao', 'code', attempt)

    def test_http_errors_timeouts_redirects_and_large_payloads_are_bounded(self):
        with patch('accounts.social_services.requests.request', side_effect=requests.Timeout()):
            with self.assertRaises(SocialLoginError):
                provider_json('GET', 'https://example.test')
        for status, chunks in ((302, []), (200, [b'x' * 65537]), (200, [b'not-json'])):
            response = Mock(status_code=status)
            response.iter_content.return_value = chunks
            response.__enter__ = Mock(return_value=response)
            response.__exit__ = Mock(return_value=False)
            with patch('accounts.social_services.requests.request', return_value=response) as request:
                with self.assertRaises(SocialLoginError):
                    provider_json('GET', 'https://example.test')
                self.assertFalse(request.call_args.kwargs['allow_redirects'])

    def test_development_log_redacts_callback_code_and_state(self):
        from common.logging import RedactSocialCallback
        record = logging.LogRecord('django.server', logging.INFO, '', 0,
                                   '"GET %s HTTP/1.1" %s',
                                   ('/api/accounts/google/callback/?code=secret&state=secret', 302), None)
        RedactSocialCallback().filter(record)
        self.assertNotIn('secret', record.getMessage())
        self.assertIn('HTTP/1.1', record.getMessage())
