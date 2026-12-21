from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers import StrictSerializer
from companies.models import Company
from .dart_comparison import compare_companies
from .dart_strategy import run_strategy
from industry_radar.ai_client import AIError


class DartComparisonQuery(StrictSerializer):
    company_id = serializers.IntegerField(min_value=1)
    peer_id = serializers.IntegerField(min_value=1)
    year = serializers.IntegerField(min_value=2015, max_value=9999, required=False)
    scope = serializers.ChoiceField(choices=['CFS', 'OFS'], required=False)
    as_of = serializers.DateField(default=timezone.localdate)

    def validate(self, attrs):
        if attrs['company_id'] == attrs['peer_id']:
            raise serializers.ValidationError({'peer_id': '비교할 다른 기업을 골라 주세요.'})
        if attrs['as_of'] > timezone.localdate():
            raise serializers.ValidationError({'as_of': '미래 기준일은 사용할 수 없습니다.'})
        return attrs


class DartComparisonView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        query = DartComparisonQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        company = get_object_or_404(Company, pk=params['company_id'])
        peer = get_object_or_404(Company, pk=params['peer_id'])
        return Response(compare_companies(company, peer, params.get('year'), params.get('scope'), params['as_of']))


class DartStrategyInput(DartComparisonQuery):
    external_ai_consent = serializers.BooleanField()

    def validate_external_ai_consent(self, value):
        if not value:
            raise serializers.ValidationError('공시 근거의 외부 AI 전송에 동의해 주세요.')
        return value


class DartStrategyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DartStrategyInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data
        company = get_object_or_404(Company, pk=params['company_id'])
        peer = get_object_or_404(Company, pk=params['peer_id'])
        try:
            response = Response(run_strategy(request.user, company, peer, params))
        except AIError as error:
            code = str(error)
            response = Response({'error': {'code': code, 'message': '전략 분석을 검증하지 못했습니다.', 'fields': {}}},
                                status=502 if code.startswith('STRATEGY_') else 504 if 'TIMEOUT' in code else 503)
        response['Cache-Control'] = 'no-store'
        return response
