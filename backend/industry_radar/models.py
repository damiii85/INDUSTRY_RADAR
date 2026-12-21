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


class CompanyFinancialSnapshot(models.Model):
    report = models.ForeignKey(BusinessReport, on_delete=models.PROTECT)
    scope = models.CharField(max_length=3, choices=[('CFS', '연결'), ('OFS', '별도')])
    currency = models.CharField(max_length=3)
    accounts = models.JSONField(default=dict)
    source_hash = models.CharField(max_length=64)
    collected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['report', 'scope'], name='financial_report_scope_uq',
        )]


class ReportOperatingFact(models.Model):
    block = models.ForeignKey(SourceBlock, on_delete=models.PROTECT)
    unit_block = models.ForeignKey(
        SourceBlock, on_delete=models.PROTECT, null=True, blank=True,
        related_name='operating_units',
    )
    metric_key = models.SlugField(max_length=80)
    label = models.CharField(max_length=100)
    reported_value = models.CharField(max_length=200)
    unit = models.CharField(max_length=20, blank=True)
    scope = models.CharField(max_length=180, blank=True)
    row_index = models.PositiveSmallIntegerField()
    column_index = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['block', 'metric_key'], name='operating_block_metric_uq',
        )]


class RevenueStructure(models.Model):
    """One explicitly reviewed accounting/classification basis for a period."""

    report = models.ForeignKey('BusinessReport', on_delete=models.PROTECT)
    period_start = models.DateField()
    period_end = models.DateField()
    period_kind = models.CharField(max_length=16)  # annual/quarter/half_year/ytd
    accounting_scope = models.CharField(max_length=16)  # consolidated/separate
    accounting_basis = models.CharField(max_length=80)
    classification_basis = models.CharField(max_length=120)
    coverage_status = models.CharField(max_length=16, default='partial')
    currency = models.CharField(max_length=3)
    unit_multiplier = models.PositiveBigIntegerField(default=1)
    total_revenue = models.DecimalField(max_digits=28, decimal_places=6, null=True, blank=True)
    total_evidence = models.JSONField(default=list)
    input_hash = models.CharField(max_length=64)
    review_status = models.CharField(default='review_required')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['report', 'period_start', 'period_end', 'period_kind',
                    'accounting_scope', 'accounting_basis', 'classification_basis', 'currency'],
            name='revenue_structure_basis_uq',
        )]


class RevenueSegment(models.Model):
    structure = models.ForeignKey(RevenueStructure, on_delete=models.PROTECT,
                                 related_name='segments')
    label = models.CharField(max_length=200)
    # Explicit reviewed mapping, never generated from similar labels automatically.
    comparable_key = models.CharField(max_length=120, blank=True)
    case = models.ForeignKey(BusinessCase, on_delete=models.PROTECT, null=True, blank=True)
    revenue = models.DecimalField(max_digits=28, decimal_places=6)
    reported_share = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    amount_precision = models.CharField(max_length=16, default='exact')
    evidence = models.JSONField(default=list)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['structure', 'label'],
                                               name='revenue_segment_label_uq')]


class CompanyEvidenceSnapshot(models.Model):
    """Sanitized public-source context, isolated from approved DART/AI facts."""

    company = models.ForeignKey('companies.Company', on_delete=models.PROTECT)
    provider = models.CharField(max_length=16)
    scope_key = models.CharField(max_length=120)
    payload = models.JSONField(default=dict)
    content_hash = models.CharField(max_length=64)
    collected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['company', 'provider', 'scope_key', 'content_hash'],
            name='company_evidence_content_uq',
        )]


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


class InsightPostScrap(models.Model):
    post = models.ForeignKey(InsightPost, on_delete=models.CASCADE, related_name="scraps")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "post"], name="insight_post_scrap_unique"),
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
