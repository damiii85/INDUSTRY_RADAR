from rest_framework import serializers

from accounts.serializers import StrictSerializer


class MemberAnalysisRequestSerializer(StrictSerializer):
    expected_profile_hash = serializers.RegexField(r'\A[0-9a-f]{64}\Z')
    external_ai_consent = serializers.BooleanField()

    def validate_external_ai_consent(self, value):
        if not value:
            raise serializers.ValidationError('외부 AI 전송 안내를 확인해 주세요.')
        return value
