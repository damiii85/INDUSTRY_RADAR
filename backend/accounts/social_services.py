"""Bounded authorization-code login using provider-issued userinfo identities."""

import base64
import hashlib
import json
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, AuthenticationFailed

from .models import AccountProfile, SocialAccount, SocialLoginAttempt


PROVIDERS = {
    'google': {
        'authorize': 'https://accounts.google.com/o/oauth2/v2/auth',
        'token': 'https://oauth2.googleapis.com/token',
        'userinfo': 'https://openidconnect.googleapis.com/v1/userinfo',
    },
    'kakao': {
        'authorize': 'https://kauth.kakao.com/oauth/authorize',
        'token': 'https://kauth.kakao.com/oauth/token',
        'userinfo': 'https://kapi.kakao.com/v2/user/me',
    },
}
COOKIE_NAME = 'radar_social_state'
COOKIE_PATH = '/api/accounts/'
COOKIE_SALT = 'accounts.social-login.v1'
LIFETIME = 600


class SocialLoginError(APIException):
    status_code = 503
    default_code = 'social_login_unavailable'
    default_detail = '소셜 로그인 연결을 확인하지 못했습니다. 다시 시작해 주세요.'


def provider_config(provider):
    if provider not in PROVIDERS:
        raise SocialLoginError()
    prefix = provider.upper()
    config = {**PROVIDERS[provider], **{
        key: getattr(settings, f'{prefix}_{key.upper()}', '').strip()
        for key in ('client_id', 'client_secret', 'redirect_uri')
    }}
    try:
        uri = urlsplit(config['redirect_uri'])
    except ValueError:
        raise SocialLoginError() from None
    local_http = uri.scheme == 'http' and uri.hostname in ('localhost', '127.0.0.1')
    if (not all(config[key] for key in ('client_id', 'client_secret', 'redirect_uri'))
            or not uri.netloc or not (uri.scheme == 'https' or local_http)
            or uri.fragment or uri.query or uri.username or uri.password):
        raise SocialLoginError('개발자 앱 키와 Redirect URI 설정이 필요합니다.')
    return config


def start_login(provider, return_path, consent_document):
    config = provider_config(provider)
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48) if provider == 'google' else ''
    SocialLoginAttempt.objects.create(
        state_hash=hashlib.sha256(state.encode()).hexdigest(), provider=provider,
        code_verifier=verifier, return_path=return_path,
        consent_document=consent_document,
        expires_at=timezone.now() + timedelta(seconds=LIFETIME),
    )
    params = {'client_id': config['client_id'], 'redirect_uri': config['redirect_uri'],
              'response_type': 'code', 'state': state}
    if provider == 'google':
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        params.update(scope='openid email', code_challenge=challenge,
                      code_challenge_method='S256')
    return config['authorize'] + '?' + urlencode(params), state


def consume_attempt(provider, state, browser_state):
    if (not state or len(state) > 200 or not browser_state
            or not secrets.compare_digest(state.encode(), browser_state.encode())):
        raise AuthenticationFailed('로그인 요청이 일치하지 않습니다. 다시 시작해 주세요.')
    now = timezone.now()
    attempt = SocialLoginAttempt.objects.filter(
        state_hash=hashlib.sha256(state.encode()).hexdigest(), provider=provider,
        consumed=False, expires_at__gt=now,
    ).first()
    if not attempt or not SocialLoginAttempt.objects.filter(
        pk=attempt.pk, consumed=False, expires_at__gt=now,
    ).update(consumed=True, code_verifier=''):
        raise AuthenticationFailed('만료되었거나 이미 사용한 로그인 요청입니다.')
    return attempt


def provider_json(method, url, **kwargs):
    """Do not follow redirects or expose provider responses/tokens in errors."""
    try:
        with requests.request(method, url, timeout=(5, 15), allow_redirects=False,
                              stream=True, **kwargs) as response:
            if response.status_code != 200:
                raise SocialLoginError()
            content = bytearray()
            for chunk in response.iter_content(8192):
                content.extend(chunk)
                if len(content) > 65536:
                    raise SocialLoginError()
            data = json.loads(content)
            if not isinstance(data, dict):
                raise SocialLoginError()
            return data
    except (requests.RequestException, ValueError, UnicodeError):
        raise SocialLoginError() from None


def exchange_identity(provider, code, attempt):
    config = provider_config(provider)
    form = {'grant_type': 'authorization_code', 'client_id': config['client_id'],
            'client_secret': config['client_secret'], 'redirect_uri': config['redirect_uri'],
            'code': code}
    if provider == 'google':
        form['code_verifier'] = attempt.code_verifier
    token = provider_json('POST', config['token'], data=form)
    access = token.get('access_token')
    token_type = token.get('token_type')
    if (not isinstance(access, str) or not access or len(access) > 16384
            or not isinstance(token_type, str) or token_type.lower() != 'bearer'):
        raise SocialLoginError()
    # Identity comes from the provider's HTTPS API with the issued access token.
    # Unverified browser claims or decoded ID-token payloads are never accepted.
    identity = provider_json('GET', config['userinfo'], headers={'Authorization': f'Bearer {access}'})
    email = ''
    if provider == 'google':
        subject = identity.get('sub')
        if identity.get('email_verified') is True:
            email = identity.get('email', '')
    else:
        subject = identity.get('id')
        if type(subject) is not int or subject <= 0:
            raise SocialLoginError()
        subject = str(subject)
        # Email and profile are optional; Kakao account ID alone enables login.
    if not isinstance(subject, str) or not subject.strip() or len(subject) > 255:
        raise SocialLoginError()
    if not isinstance(email, str) or len(email) > 254:
        email = ''
    return subject, email


def social_user(provider, subject, email):
    account = SocialAccount.objects.select_related('user').filter(
        provider=provider, provider_subject=subject).first()
    if not account:
        try:
            with transaction.atomic():
                user = get_user_model().objects.create_user(
                    username=f'{provider}_{secrets.token_hex(16)}', email=email, password=None)
                AccountProfile.objects.create(user=user, nickname='탐색자_' + secrets.token_hex(4))
                account = SocialAccount.objects.create(user=user, provider=provider, provider_subject=subject)
        except IntegrityError:
            # Concurrent first login resolves through the provider/subject constraint.
            account = SocialAccount.objects.select_related('user').filter(
                provider=provider, provider_subject=subject).first()
            if account is None:
                raise SocialLoginError() from None
    if not account.user.is_active:
        raise AuthenticationFailed('로그인할 수 없는 계정입니다.')
    return account.user
