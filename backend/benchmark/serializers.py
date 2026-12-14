from rest_framework import serializers
from django.utils import timezone

from accounts.serializers import StrictSerializer


class MemberAnalysisRequestSerializer(StrictSerializer):
    expected_profile_hash = serializers.RegexField(r'\A[0-9a-f]{64}\Z')
    external_ai_consent = serializers.BooleanField()

    def validate_external_ai_consent(self, value):
        if not value:
            raise serializers.ValidationError('외부 AI 전송 안내를 확인해 주세요.')
        return value


class RecommendationScopeSerializer(StrictSerializer):
    company_id = serializers.IntegerField(min_value=1, required=False)
    as_of = serializers.DateField(default=timezone.localdate)
    candidate_years = serializers.ListField(
        child=serializers.IntegerField(min_value=2021, max_value=2025),
        min_length=1, max_length=5, default=lambda: [2021, 2022, 2023, 2024],
    )
    limit = serializers.IntegerField(min_value=1, max_value=5, default=3)

    def validate_as_of(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError('자료 기준일은 오늘 이후로 지정할 수 없습니다.')
        return value

    def validate_candidate_years(self, values):
        if len(values) != len(set(values)):
            raise serializers.ValidationError('비교 연도는 중복 없이 선택해 주세요.')
        return sorted(values)


class MemberRecommendationRequestSerializer(RecommendationScopeSerializer):
    analysis_id = serializers.IntegerField(min_value=1)
    expected_profile_hash = serializers.RegexField(r'\A[0-9a-f]{64}\Z')
    generate_explanation = serializers.BooleanField(default=False)
    external_ai_consent = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs['generate_explanation'] and not attrs['external_ai_consent']:
            raise serializers.ValidationError({
                'external_ai_consent': ['AI 설명에 보낼 정보와 목적을 확인해 주세요.'],
            })
        return attrs
