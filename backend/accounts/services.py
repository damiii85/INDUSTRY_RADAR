from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken


def login_user(request, login_id, password):
    user = authenticate(request=request, username=login_id, password=password)
    if user is None or not user.is_active:
        raise AuthenticationFailed("아이디 또는 비밀번호를 확인해 주세요.")
    refresh = RefreshToken.for_user(user)
    return user, str(refresh.access_token), str(refresh)


@transaction.atomic
def rotate_refresh(raw_token):
    try:
        refresh = RefreshToken(raw_token)
        # Serialize refresh consumption on PostgreSQL to prevent concurrent replay.
        OutstandingToken.objects.select_for_update().get(jti=refresh["jti"])
        refresh.check_blacklist()
        user = get_user_model().objects.filter(
            pk=refresh["user_id"], is_active=True,
        ).first()
        if user is None:
            raise AuthenticationFailed("다시 로그인해 주세요.")
        refresh.blacklist()
        replacement = RefreshToken.for_user(user)
        return str(replacement.access_token), str(replacement)
    except (TokenError, KeyError, OutstandingToken.DoesNotExist) as exc:
        raise AuthenticationFailed("다시 로그인해 주세요.") from exc


def revoke_refresh(raw_token):
    if not raw_token:
        return
    try:
        RefreshToken(raw_token).blacklist()
    except TokenError:
        # Logout is idempotent, including expired or already revoked cookies.
        pass
