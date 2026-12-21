import secrets

from django.conf import settings
from django.db import transaction
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, ValidationError
from django.middleware.csrf import get_token, rotate_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from companies.models import Company

from .serializers import EmptySerializer, LoginSerializer, SignupSerializer, UserSerializer
from .services import login_user, revoke_refresh, rotate_refresh
from .models import AccountProfile, MemberCompanyProfile
from .serializers import (
    AnalysisTargetSerializer, CompanyProfileSerializer, NicknameSerializer,
)


class AuthThrottle(AnonRateThrottle):
    scope = "auth"


class PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        return "Bearer"

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class CsrfView(PublicView):
    def get(self, request):
        return Response({"csrf_token": get_token(request)})


def set_refresh_cookie(response, refresh):
    response.set_cookie(
        settings.JWT_REFRESH_COOKIE_NAME, refresh,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True, secure=settings.JWT_REFRESH_COOKIE_SECURE,
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
        path=settings.JWT_REFRESH_COOKIE_PATH,
    )


@method_decorator(csrf_protect, name="dispatch")
class SignupView(PublicView):
    throttle_classes = [AuthThrottle]

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"user": UserSerializer(user).data}, status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
class LoginView(PublicView):
    throttle_classes = [AuthThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, access, refresh = login_user(request, **serializer.validated_data)
        # A new login replaces and revokes this browser's previous refresh.
        revoke_refresh(request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME))
        rotate_token(request)
        response = Response({
            "access": access, "user": UserSerializer(user).data,
            "csrf_token": get_token(request),
        })
        set_refresh_cookie(response, refresh)
        return response


@method_decorator(csrf_protect, name="dispatch")
class RefreshView(PublicView):
    throttle_classes = [AuthThrottle]

    def post(self, request):
        serializer = EmptySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        if not raw:
            raise AuthenticationFailed("다시 로그인해 주세요.")
        access, refresh = rotate_refresh(raw)
        response = Response({"access": access})
        set_refresh_cookie(response, refresh)
        return response


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(PublicView):
    def post(self, request):
        serializer = EmptySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        revoke_refresh(request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME))
        response = Response(status=status.HTTP_204_NO_CONTENT)
        response.delete_cookie(
            settings.JWT_REFRESH_COOKIE_NAME,
            path=settings.JWT_REFRESH_COOKIE_PATH,
            samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
        )
        return response


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        response = Response({"user": UserSerializer(request.user).data})
        response["Cache-Control"] = "no-store"
        return response

    def patch(self, request):
        serializer = NicknameSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            profile = AccountProfile.objects.filter(user=request.user).first()
            if profile and profile.nickname_changed_at is not None:
                error = APIException("닉네임은 한 번만 변경할 수 있습니다.")
                error.status_code = 409
                raise error
            if profile and profile.nickname == serializer.validated_data["nickname"]:
                raise ValidationError({"nickname": ["현재와 다른 닉네임을 입력해 주세요."]})
            AccountProfile.objects.update_or_create(
                user=request.user,
                defaults={**serializer.validated_data, "nickname_changed_at": timezone.now()},
            )
        response = Response({"user": UserSerializer(request.user).data})
        response["Cache-Control"] = "no-store"
        return response


class CompanyProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = MemberCompanyProfile.objects.filter(user=request.user).first()
        return Response({
            "company_profile": CompanyProfileSerializer(profile).data if profile else None,
            "industries": [
                {"value": value, "label": label}
                for value, label in MemberCompanyProfile.Industry.choices
            ],
        }, headers={"Cache-Control": "no-store"})

    def put(self, request):
        serializer = CompanyProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # User-entered company data never overwrites the public Company record.
        # The same user lock serializes profile edits and AI reservations.
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            profile, created = MemberCompanyProfile.objects.update_or_create(
                user=request.user,
                defaults={**serializer.validated_data, "company": None},
            )
        return Response(
            {"company_profile": CompanyProfileSerializer(profile).data},
            status=201 if created else 200,
            headers={"Cache-Control": "no-store"},
        )


class AnalysisTargetView(APIView):
    permission_classes = [IsAuthenticated]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    def target_response(self, company):
        target = None
        if company is not None:
            target = {
                'id': company.pk, 'name': company.name,
                'stock_code': company.stock_code, 'corp_code': company.corp_code,
                'industry_code': company.industry_code,
            }
        return Response({'target': target})

    def get(self, request):
        profile = AccountProfile.objects.filter(user=request.user).select_related(
            'analysis_company',
        ).first()
        return self.target_response(profile.analysis_company if profile else None)

    def put(self, request):
        data = AnalysisTargetSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        company = Company.objects.filter(pk=data.validated_data['company_id']).first()
        if company is None:
            raise NotFound('분석 대상 기업을 찾을 수 없습니다.')
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            profile, _ = AccountProfile.objects.get_or_create(
                user=request.user, defaults={'nickname': '탐색자_' + secrets.token_hex(4)},
            )
            profile.analysis_company = company
            profile.save(update_fields=['analysis_company', 'updated_at'])
        return self.target_response(company)

    def delete(self, request):
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            AccountProfile.objects.filter(user=request.user).update(
                analysis_company=None, updated_at=timezone.now(),
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
