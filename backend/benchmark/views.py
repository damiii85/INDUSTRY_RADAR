from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    MemberAnalysisRequestSerializer, MemberRecommendationRequestSerializer,
    RecommendationScopeSerializer,
)
from .recommendation_service import get_recommendations, run_recommendations
from .services import get_member_analysis, run_member_analysis


class MemberAnalysisView(APIView):
    permission_classes = [IsAuthenticated]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response

    def get(self, request):
        return Response(get_member_analysis(request.user))

    def post(self, request):
        serializer = MemberAnalysisRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(run_member_analysis(
            request.user, serializer.validated_data['expected_profile_hash'],
        ))


class MemberRecommendationView(MemberAnalysisView):
    def get(self, request):
        serializer = RecommendationScopeSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        return Response(get_recommendations(request.user, serializer.validated_data))

    def post(self, request):
        serializer = MemberRecommendationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(run_recommendations(request.user, serializer.validated_data))
