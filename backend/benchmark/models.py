"""Private member analysis and durable reservations for paid AI calls."""

from django.conf import settings
from django.db import models
from pgvector.django import VectorField


class MemberAnalysis(models.Model):
    class Status(models.TextChoices):
        RUNNING = 'running', '처리 중'
        NEEDS_INFORMATION = 'needs_more_information', '추가 정보 필요'
        READY = 'ready_for_comparison', '비교 준비 완료'
        FAILED = 'failed', '실패'

    profile = models.ForeignKey(
        'accounts.MemberCompanyProfile', on_delete=models.CASCADE,
        related_name='analyses',
    )
    profile_hash = models.CharField(max_length=64)
    feature_input_hash = models.CharField(max_length=64)
    processing_key = models.CharField(max_length=64)
    provider_signature = models.CharField(max_length=64)
    status = models.CharField(max_length=32, choices=Status, default=Status.RUNNING)
    facts = models.JSONField(default=dict)
    feature_text = models.TextField(blank=True)
    feature_hash = models.CharField(max_length=64, blank=True)
    embedding = VectorField(dimensions=1536, null=True, blank=True)
    embedding_model = models.CharField(max_length=200)
    embedding_dimensions = models.PositiveSmallIntegerField(null=True, blank=True)
    llm_model = models.CharField(max_length=200)
    prompt_version = models.CharField(max_length=64)
    schema_version = models.CharField(max_length=64)
    validation = models.JSONField(default=dict)
    recommendation_cache = models.JSONField(default=dict)
    error_code = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['profile', 'processing_key'], name='member_analysis_key_uq',
            ),
            models.CheckConstraint(
                condition=(models.Q(embedding_dimensions__isnull=True)
                           | models.Q(embedding_dimensions=1536)),
                name='member_embedding_dimensions_ck',
            ),
        ]
        indexes = [models.Index(
            fields=['profile', '-created_at'], name='member_analysis_latest_ix',
        )]


class SavedComparisonReport(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    comparison_version = models.CharField(max_length=64)
    comparison = models.JSONField()
    strategy = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'comparison_version'], name='saved_comparison_version_uq',
            ),
        ]


class AIUsageEvent(models.Model):
    class Status(models.TextChoices):
        RUNNING = 'running', '실행 예약'
        SUCCEEDED = 'succeeded', '완료'
        FAILED = 'failed', '실패'
        UNCERTAIN = 'uncertain', '과금 여부 불명'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='ai_usage_events',
    )
    request_key = models.CharField(max_length=64)
    operation = models.CharField(max_length=40, default='company_analysis')
    status = models.CharField(max_length=20, choices=Status, default=Status.RUNNING)
    reserved_calls = models.PositiveSmallIntegerField()
    actual_calls = models.PositiveSmallIntegerField(default=0)
    events = models.JSONField(default=list)
    safe_error_code = models.CharField(max_length=80, blank=True)
    response_cache = models.JSONField(default=dict)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'operation', 'request_key'], name='ai_request_key_uq',
            ),
            models.UniqueConstraint(
                fields=['user'], condition=models.Q(status='running'),
                name='ai_one_running_per_user_uq',
            ),
        ]
        indexes = [models.Index(
            fields=['user', 'operation', 'created_at'], name='ai_usage_daily_ix',
        )]
