from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import MemberConsent
from .policies import has_current_consent, policy_document, save_consent, validate_acceptance
from .serializers import ConsentInput, EmptySerializer, UserSerializer
from .services import revoke_refresh
from .views import PublicView


class PolicyView(PublicView):
    def get(self, request):
        return Response(policy_document())


class SessionStatusView(PublicView):
    def get(self, request):
        # Do not create a CSRF cookie for visitors who have never logged in.
        return Response({'has_refresh_cookie': bool(request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME))})


@method_decorator(csrf_protect, name='dispatch')
class MemberConsentView(APIView):
    permission_classes = [IsAuthenticated]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    def get(self, request):
        records = MemberConsent.objects.filter(user=request.user).order_by('-accepted_at', '-pk')[:20]
        return Response({'requires_consent': not has_current_consent(request.user), 'records': [{
            'policy_version': row.policy_version, 'source': row.source,
            'accepted_at': row.accepted_at.isoformat(),
            'withdrawn_at': row.withdrawn_at.isoformat() if row.withdrawn_at else None,
        } for row in records]})

    def post(self, request):
        serializer = ConsentInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        document = validate_acceptance(serializer.validated_data)
        save_consent(request.user, document, 'member')
        return Response({'user': UserSerializer(request.user).data})

    def delete(self, request):
        serializer = EmptySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            MemberConsent.objects.filter(user=request.user, withdrawn_at__isnull=True).update(
                withdrawn_at=timezone.now())
        revoke_refresh(request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME))
        response = Response(status=204)
        response.delete_cookie(settings.JWT_REFRESH_COOKIE_NAME,
                               path=settings.JWT_REFRESH_COOKIE_PATH,
                               samesite=settings.JWT_REFRESH_COOKIE_SAMESITE)
        response.delete_cookie(settings.CSRF_COOKIE_NAME, path=settings.CSRF_COOKIE_PATH,
                               samesite=settings.CSRF_COOKIE_SAMESITE)
        response.delete_cookie('radar_social_state', path='/api/accounts/', samesite='Lax')
        return response
