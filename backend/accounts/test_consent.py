from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from .models import MemberConsent, SocialAccount, SocialLoginAttempt
from .policies import has_current_consent, policy_document, save_consent


def consent_payload():
    document = policy_document()
    return {'terms_accepted': True, 'privacy_accepted': True, 'cookies_accepted': True,
            'policy_version': document['version'], 'document_hash': document['document_hash']}


class ConsentTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username='consent-member')
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(self.user)}')
        self.url = '/api/accounts/me/consents/'

    def test_existing_members_are_not_backfilled_and_private_apis_are_blocked(self):
        self.assertFalse(has_current_consent(self.user))
        self.assertTrue(self.client.get('/api/accounts/me/').data['user']['requires_consent'])
        response = self.client.get('/api/accounts/me/company/')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data['error']['code'], 'consent_required')
        self.assertEqual(APIClient().get('/api/companies/').status_code, 200)

    def test_each_required_acceptance_and_latest_document_are_enforced(self):
        for key in ('terms_accepted', 'privacy_accepted', 'cookies_accepted'):
            response = self.client.post(self.url, {**consent_payload(), key: False}, format='json')
            self.assertEqual(response.status_code, 400)
        response = self.client.post(self.url, {**consent_payload(), 'document_hash': 'old'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(MemberConsent.objects.exists())

    def test_record_contains_exact_document_and_timestamp_idempotently(self):
        for _ in range(2):
            result = self.client.post(self.url, consent_payload(), format='json')
            self.assertEqual(result.status_code, 200)
            self.assertFalse(result.data['user']['requires_consent'])
        record = MemberConsent.objects.get()
        self.assertEqual(record.document, policy_document())
        self.assertIsNotNone(record.accepted_at)
        self.assertEqual(self.client.get('/api/accounts/me/company/').status_code, 200)

    def test_withdrawal_blocks_existing_access_and_preserves_history(self):
        self.client.post(self.url, consent_payload(), format='json')
        response = self.client.delete(self.url, {}, format='json')
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.cookies['radar_refresh']['max-age'], 0)
        self.assertEqual(response.cookies['csrftoken']['max-age'], 0)
        self.assertFalse(has_current_consent(self.user))
        self.assertIsNotNone(MemberConsent.objects.get().withdrawn_at)
        self.assertEqual(self.client.get('/api/accounts/me/company/').status_code, 403)
        self.assertEqual(self.client.post(self.url, consent_payload(), format='json').status_code, 200)
        self.assertEqual(MemberConsent.objects.count(), 2)

    def test_policy_change_requires_new_consent(self):
        save_consent(self.user, policy_document(), 'member')
        with override_settings(PRIVACY_CONTACT_EMAIL='team@example.test'):
            self.assertFalse(has_current_consent(self.user))
            self.assertEqual(self.client.get('/api/accounts/me/company/').status_code, 403)

    def test_consent_write_requires_csrf_and_records_are_private(self):
        strict = APIClient(enforce_csrf_checks=True)
        strict.credentials(HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(self.user)}')
        self.assertEqual(strict.post(self.url, consent_payload(), format='json').status_code, 403)
        csrf = strict.get('/api/accounts/csrf/').data['csrf_token']
        self.assertEqual(strict.post(self.url, consent_payload(), format='json',
                                     HTTP_X_CSRFTOKEN=csrf).status_code, 200)
        other = get_user_model().objects.create_user(username='other-consent-member')
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(other)}')
        self.assertEqual(client.get(self.url).data['records'], [])

    def test_anonymous_visits_do_not_create_cookies_and_policy_is_public(self):
        client = APIClient()
        response = client.get('/api/accounts/session-status/')
        self.assertEqual(response.data, {'has_refresh_cookie': False})
        self.assertFalse(response.cookies)
        policy = client.get('/api/accounts/policies/')
        self.assertEqual(policy.status_code, 200)
        self.assertFalse(policy.cookies)
        self.assertTrue(all(cookie['required'] for cookie in policy.data['cookies']))

    def test_cookie_notice_matches_configuration_and_contact_is_not_invented(self):
        document = policy_document()
        self.assertEqual({row['name'] for row in document['cookies']},
                         {'csrftoken', 'radar_refresh', 'radar_social_state'})
        with override_settings(PRIVACY_CONTACT_EMAIL=''):
            self.assertFalse(policy_document()['contact_ready'])

    def test_signup_without_consent_does_not_create_member(self):
        response = APIClient().post('/api/accounts/signup/', {
            'login_id': 'noaccept', 'password': 'Some-Strong-Pass!27',
            'password_confirm': 'Some-Strong-Pass!27', 'email': 'member@example.test',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(get_user_model().objects.filter(username='noaccept').exists())

    @override_settings(GOOGLE_CLIENT_ID='test', GOOGLE_CLIENT_SECRET='secret',
                       GOOGLE_REDIRECT_URI='http://localhost:5173/api/accounts/google/callback/')
    def test_social_start_without_consent_makes_no_attempt(self):
        response = APIClient().post('/api/accounts/social/google/start/', {}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(SocialLoginAttempt.objects.exists())
        self.assertFalse(SocialAccount.objects.exists())
