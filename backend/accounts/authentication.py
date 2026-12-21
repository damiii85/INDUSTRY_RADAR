from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication

from .policies import has_current_consent


class ConsentRequired(PermissionDenied):
    error_code = 'consent_required'
    default_detail = '회원 기능을 이용하려면 최신 개인정보 안내와 약관을 확인하고 동의해 주세요.'


class ConsentJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        consent_route = request.path == '/api/accounts/me/consents/'
        account_status = request.path == '/api/accounts/me/' and request.method == 'GET'
        if not (consent_route or account_status) and not has_current_consent(user):
            raise ConsentRequired()
        return user, token
