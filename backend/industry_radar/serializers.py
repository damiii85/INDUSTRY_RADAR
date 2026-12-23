from rest_framework import serializers
from django.utils import timezone

from accounts.serializers import StrictSerializer
from companies.models import Company


class RagInput(StrictSerializer):
    company_id = serializers.IntegerField(min_value=1)
    case_id = serializers.IntegerField(min_value=1)
    years = serializers.ListField(child=serializers.IntegerField(min_value=2021, max_value=2025),
                                  min_length=1, max_length=3)
    as_of = serializers.DateField(default=timezone.localdate)
    question = serializers.CharField(min_length=2, max_length=500)
    external_ai_consent = serializers.BooleanField()
    previous_questions = serializers.ListField(
        child=serializers.CharField(min_length=2, max_length=500), max_length=3,
        required=False, default=list,
    )

    def validate(self, attrs):
        if not attrs['external_ai_consent']:
            raise serializers.ValidationError({'external_ai_consent': '질문과 공시 발췌의 외부 AI 전송에 동의해 주세요.'})
        if attrs['as_of'] > timezone.localdate() or len(set(attrs['years'])) != len(attrs['years']):
            raise serializers.ValidationError('기준일과 중복 연도를 확인해 주세요.')
        attrs['years'] = sorted(attrs['years'])
        return attrs


class CompanyRagInput(RagInput):
    case_id = None
    company_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    peer_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    years = serializers.ListField(child=serializers.IntegerField(min_value=2000, max_value=2100),
                                  min_length=1, max_length=3)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs.get('peer_id') == attrs['company_id']:
            raise serializers.ValidationError('서로 다른 두 기업을 선택해 주세요.')
        return attrs


class PostInput(StrictSerializer):
    title = serializers.CharField(max_length=200)
    body = serializers.CharField(max_length=10000)
    company_id = serializers.PrimaryKeyRelatedField(
        source="company", queryset=Company.objects.all(), required=False, allow_null=True,
        pk_field=serializers.IntegerField(min_value=1, max_value=2**63 - 1),
    )

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("변경할 항목을 입력해 주세요.")
        return attrs


class CommentInput(StrictSerializer):
    body = serializers.CharField(max_length=2000)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("본문을 입력해 주세요.")
        return attrs


class CommentOutput(serializers.Serializer):
    id = serializers.IntegerField()
    post_id = serializers.IntegerField()
    is_mine = serializers.BooleanField()
    body = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
    like_count = serializers.IntegerField()
    liked = serializers.BooleanField()


class PostOutput(CommentOutput):
    post_id = None
    scrapped = serializers.BooleanField()
    view_count = serializers.IntegerField()
    comment_count = serializers.IntegerField()
    company_id = serializers.IntegerField(allow_null=True)
    company_name = serializers.CharField(source="company.name", default=None)
    title = serializers.CharField()


class SavedPostOutput(serializers.Serializer):
    id = serializers.IntegerField(source="post_id")
    title = serializers.CharField(source="post.title")
    company_name = serializers.CharField(source="post.company.name", default=None)
    saved_at = serializers.DateTimeField(source="created_at")


class PageInput(StrictSerializer):
    page = serializers.IntegerField(min_value=1, max_value=2**31 - 1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=50, default=20)


class CompanyQuery(StrictSerializer):
    q = serializers.CharField(max_length=100, allow_blank=True, default="")


class PostQuery(PageInput):
    q = serializers.CharField(max_length=100, allow_blank=True, default="")
    search_by = serializers.ChoiceField(choices=("title", "body"), required=False)
    mine = serializers.BooleanField(default=False)
    company_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
