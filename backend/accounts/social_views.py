from django.conf import settings
from django.http import HttpResponseRedirect
from django.middleware.csrf import rotate_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import ConsentInput
from .policies import policy_document, save_consent, validate_acceptance
from .models import SocialAccount
from django.db import transaction
from .services import revoke_refresh
from .social_services import (
    COOKIE_NAME, COOKIE_PATH, COOKIE_SALT, LIFETIME, SocialLoginError,
    consume_attempt, exchange_identity, provider_config, social_user, start_login,
)
from .views import AuthThrottle, PublicView, set_refresh_cookie


class SocialStartInput(ConsentInput):
    login_only = serializers.BooleanField(default=False)
    next = serializers.RegexField(
        regex=r'\A/(?:companies(?:/compare|/[0-9]+)?|mypage(?:/company|/reports/[0-9]+)?|insights(?:/new|/[0-9]+(?:/edit)?)?)\Z',
        max_length=500, default='/companies')

    def get_fields(self):
        fields = super().get_fields()
        for name in ConsentInput().fields:
            fields[name].required = False
        return fields

    def validate(self, attrs):
        if attrs['login_only']:
            if set(attrs) & set(ConsentInput().fields):
                raise serializers.ValidationError('로그인 요청과 신규 가입 동의는 따로 보내 주세요.')
            return attrs
        return super().validate(attrs)


class SocialProvidersView(PublicView):
    def get(self, request):
        available = {}
        for provider in ('google', 'kakao'):
            try:
                provider_config(provider)
                available[provider] = True
            except SocialLoginError:
                available[provider] = False
        return Response({'providers': available})


@method_decorator(csrf_protect, name='dispatch')
class SocialStartView(PublicView):
    throttle_classes = [AuthThrottle]

    def post(self, request, provider):
        serializer = SocialStartInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = {} if serializer.validated_data['login_only'] else validate_acceptance(serializer.validated_data)
        url, state = start_login(provider, serializer.validated_data['next'], document)
        response = Response({'authorization_url': url})
        response.set_signed_cookie(COOKIE_NAME, state, salt=COOKIE_SALT, max_age=LIFETIME,
                                   httponly=True, secure=not settings.DEBUG,
                                   samesite='Lax', path=COOKIE_PATH)
        return response


class SocialCallbackView(PublicView):
    throttle_classes = [AuthThrottle]

    def get(self, request, provider):
        response = HttpResponseRedirect('/login?social_error=failed')
        response['Referrer-Policy'] = 'no-referrer'
        try:
            if any(len(request.query_params.getlist(key)) > 1 for key in ('code', 'state', 'error')):
                raise AuthenticationFailed()
            attempt = consume_attempt(provider, request.query_params.get('state', ''),
                                      request.get_signed_cookie(COOKIE_NAME, default='',
                                                                salt=COOKIE_SALT, max_age=LIFETIME))
            if request.query_params.get('error'):
                response['Location'] = '/login?social_error=cancelled'
                return response
            if attempt.consent_document and attempt.consent_document != policy_document():
                raise AuthenticationFailed('동의 안내가 변경되었습니다. 로그인을 다시 시작해 주세요.')
            code = request.query_params.get('code', '')
            if not code or len(code) > 4096:
                raise AuthenticationFailed()
            subject, email = exchange_identity(provider, code, attempt)
            with transaction.atomic():
                if attempt.consent_document:
                    user = social_user(provider, subject, email)
                    save_consent(user, attempt.consent_document, provider)
                else:
                    account = SocialAccount.objects.select_related('user').filter(
                        provider=provider, provider_subject=subject).first()
                    if account is None:
                        response['Location'] = '/signup?social_signup=1'
                        return response
                    if not account.user.is_active:
                        raise AuthenticationFailed()
                    user = account.user
            refresh = RefreshToken.for_user(user)
            revoke_refresh(request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME))
            rotate_token(request)
            response['Location'] = attempt.return_path
            set_refresh_cookie(response, str(refresh))
        except (AuthenticationFailed, SocialLoginError):
            pass
        finally:
            response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, samesite='Lax')
        return response
