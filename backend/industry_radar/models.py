"""Persistent domain records; cross-record evidence checks belong in services."""

from django.conf import settings
from django.core.validators import MaxLengthValidator, RegexValidator
from django.db import models
from pgvector.django import VectorField


class BusinessReport(models.Model):
    company = models.ForeignKey('companies.Company', on_delete=models.PROTECT)
    fiscal_year = models.PositiveSmallIntegerField()
    period_end = models.DateField()
    report_type = models.CharField()
    rcept_no = models.CharField(
        max_length=14,
        validators=[RegexValidator(r"\A[0-9]{14}\Z")],
        unique=True,
    )
    filed_at = models.DateTimeField()
    filed_at_precision = models.CharField(max_length=16, default='unknown')
    report_name = models.CharField()
    is_correction = models.BooleanField(default=False)
    supersedes = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    is_current = models.BooleanField(default=True)
    is_withdrawn = models.BooleanField(default=False)
    raw_path = models.CharField()
    raw_sha256 = models.CharField(max_length=64)
    source_url = models.URLField(max_length=None)
    active_parser_version = models.CharField(null=True, blank=True)
    analysis_state = models.CharField(default='pending')
    error_code = models.CharField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["company", "fiscal_year", "report_type"],
                condition=models.Q(is_current=True),
                name="report_current_group_uq",
            ),
        ]
        indexes = [
            models.Index(
                fields=['company', 'fiscal_year', 'report_type'],
                name="businessreport_company_f_ix",
            ),
        ]


class SourceBlock(models.Model):
    report = models.ForeignKey('BusinessReport', on_delete=models.PROTECT)
    parser_version = models.CharField()
    block_key = models.CharField()
    order = models.IntegerField()
    section_path = models.JSONField(default=list)
    kind = models.CharField()
    text = models.TextField()
    text_sha256 = models.CharField(max_length=64)
    table_data = models.JSONField(null=True, blank=True)
    source_locator = models.JSONField(default=dict)
    review_state = models.CharField(default='quarantined')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['report', 'parser_version', 'block_key'],
                name="sourceblock_report_parse_uq",
            ),
        ]
        indexes = [
            models.Index(
                fields=['report', 'order'],
                name="sourceblock_report_order_ix",
            ),
        ]


class CompanySnapshot(models.Model):
    report = models.ForeignKey('BusinessReport', on_delete=models.PROTECT)
    processing_key = models.CharField(max_length=64)
    facts = models.JSONField(default=dict)
    validation = models.JSONField(default=dict)
    feature_text = models.TextField()
    feature_parts = models.JSONField(default=dict)
    llm_model = models.CharField()
    prompt_version = models.CharField()
    schema_version = models.CharField()
    review_status = models.CharField(default='pending')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=False)
    embedding = VectorField(dimensions=1536, null=True, blank=True)
    embedding_model = models.CharField()
    embedding_dimensions = models.IntegerField()
    embedding_input_hash = models.CharField(max_length=64)
    embedded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['report', 'processing_key'],
                name="companysnapshot_report_p_uq",
            ),
            models.UniqueConstraint(
                fields=["report"],
                condition=models.Q(is_active=True, review_status="approved"),
                name="snapshot_active_approved_uq",
            ),
            models.CheckConstraint(
                condition=models.Q(embedding_dimensions=1536),
                name="companysnapshot_dimensions_ck",
            ),
        ]


class BusinessCase(models.Model):
    company = models.ForeignKey('companies.Company', on_delete=models.PROTECT)
    case_key = models.CharField(max_length=120)
    title = models.CharField()
    existing_business = models.TextField()
    expansion_business = models.TextField()
    canonical_tags = models.JSONField(default=list)
    subject = models.JSONField(default=dict)
    first_event_date = models.JSONField(null=True, blank=True)
    first_observed_fiscal_year = models.IntegerField(null=True, blank=True)
    review_status = models.CharField(default='pending')
    is_active = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['company', 'case_key'],
                name="businesscase_company_cas_uq",
            ),
        ]


class CaseObservation(models.Model):
    case = models.ForeignKey('BusinessCase', on_delete=models.PROTECT)
    report = models.ForeignKey('BusinessReport', on_delete=models.PROTECT)
    event_key = models.CharField()
    product_label = models.CharField()
    change_kind = models.CharField()
    stage = models.CharField()
    event_date = models.JSONField(null=True, blank=True)
    planned_production_date = models.JSONField(null=True, blank=True)
    order_received = models.BooleanField(null=True, blank=True)
    production_confirmed = models.BooleanField(null=True, blank=True)
    revenue_confirmed = models.BooleanField(null=True, blank=True)
    summary = models.TextField()
    evidence = models.JSONField(default=list)
    validation = models.JSONField(default=dict)
    review_status = models.CharField(default='pending')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['case', 'report', 'event_key'],
                name="caseobservation_case_rep_uq",
            ),
        ]


class DocumentChunk(models.Model):
    report = models.ForeignKey('BusinessReport', on_delete=models.PROTECT)
    parser_version = models.CharField()
    chunking_version = models.CharField()
    chunk_index = models.IntegerField()
    processing_key = models.CharField(max_length=64)
    text = models.TextField()
    source_spans = models.JSONField(default=list)
    section_path = models.JSONField(default=list)
    embedding = VectorField(dimensions=1536, null=True, blank=True)
    embedding_model = models.CharField()
    embedding_dimensions = models.IntegerField()
    input_sha256 = models.CharField(max_length=64)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['report', 'processing_key', 'chunk_index'],
                name="documentchunk_report_pro_uq",
            ),
            models.CheckConstraint(
                condition=models.Q(embedding_dimensions=1536),
                name="documentchunk_dimensions_ck",
            ),
        ]
        indexes = [
            models.Index(
                fields=['report', 'is_active'],
                name="documentchunk_report_is__ix",
            ),
        ]


class InsightPost(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    company = models.ForeignKey(
        'companies.Company',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    body = models.TextField(validators=[MaxLengthValidator(10000)])
    view_count = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)


    class Meta:
        indexes = [
            models.Index(
                fields=["is_active", "created_at", "id"],
                name="post_active_created_ix",
            ),
            models.Index(
                fields=["company", "is_active", "created_at", "id"],
                name="post_company_active_ix",
            ),
        ]


class InsightComment(models.Model):
    post = models.ForeignKey('InsightPost', on_delete=models.PROTECT)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField(validators=[MaxLengthValidator(2000)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["post", "is_active", "created_at", "id"],
                name="comment_post_active_ix",
            ),
        ]


class InsightPostLike(models.Model):
    post = models.ForeignKey(InsightPost, on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["post", "user"], name="insight_post_like_unique"),
        ]


class InsightCommentLike(models.Model):
    comment = models.ForeignKey(
        InsightComment, on_delete=models.CASCADE, related_name="likes",
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["comment", "user"], name="insight_comment_like_unique"),
        ]
