"""Import explicit source-backed revenue drafts; never approve or overwrite reviews."""

import hashlib
import json

from django.db import transaction
from rest_framework import serializers

from accounts.serializers import StrictSerializer
from .models import BusinessReport, RevenueSegment, RevenueStructure
from .revenue import valid_structure


class RevenueProof(StrictSerializer):
    source_block_id = serializers.IntegerField(min_value=1)
    quote = serializers.CharField(max_length=4000, trim_whitespace=False)


class SegmentInput(StrictSerializer):
    label = serializers.CharField(max_length=200)
    comparable_key = serializers.CharField(max_length=120, default='', allow_blank=True)
    case_id = serializers.IntegerField(min_value=1, default=None, allow_null=True)
    revenue = serializers.DecimalField(max_digits=28, decimal_places=6, min_value=0)
    reported_share = serializers.DecimalField(max_digits=9, decimal_places=6,
                                               min_value=0, max_value=100, default=None, allow_null=True)
    amount_precision = serializers.ChoiceField(choices=['exact', 'approximate'], default='exact')
    evidence = RevenueProof(many=True, allow_empty=False)


class StructureInput(StrictSerializer):
    rcept_no = serializers.RegexField(r'^\d{14}$')
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    period_kind = serializers.ChoiceField(choices=['annual', 'quarter', 'half_year', 'ytd'])
    accounting_scope = serializers.ChoiceField(choices=['consolidated', 'separate'])
    accounting_basis = serializers.CharField(max_length=80)
    classification_basis = serializers.CharField(max_length=120)
    coverage_status = serializers.ChoiceField(choices=['partial', 'complete'], default='partial')
    currency = serializers.RegexField(r'^[A-Z]{3}$')
    unit_multiplier = serializers.IntegerField(min_value=1, max_value=10**12)
    total_revenue = serializers.DecimalField(max_digits=28, decimal_places=6, min_value=0,
                                              default=None, allow_null=True)
    total_evidence = RevenueProof(many=True, default=list)
    segments = SegmentInput(many=True, allow_empty=False, max_length=100)


@transaction.atomic
def import_structure(payload):
    serializer = StructureInput(data=payload)
    serializer.is_valid(raise_exception=True)
    data = dict(serializer.validated_data)
    signature = hashlib.sha256(json.dumps(data, sort_keys=True, default=str,
                                          ensure_ascii=False).encode()).hexdigest()
    try:
        report = BusinessReport.objects.select_for_update().get(rcept_no=data.pop('rcept_no'))
    except BusinessReport.DoesNotExist:
        raise serializers.ValidationError('REVENUE_REPORT_NOT_FOUND') from None
    segments = data.pop('segments')
    key_fields = ('period_start', 'period_end', 'period_kind', 'accounting_scope',
                  'accounting_basis', 'classification_basis', 'currency')
    key = {field: data[field] for field in key_fields}
    existing = RevenueStructure.objects.filter(report=report, **key).first()
    if existing:
        if existing.input_hash != signature:
            raise serializers.ValidationError('REVENUE_BASIS_ALREADY_EXISTS_REVIEW_REQUIRED')
        return existing, False
    structure = RevenueStructure.objects.create(report=report, input_hash=signature, **data)
    for row in segments:
        if row.get('case_id') is not None:
            from .models import BusinessCase
            if not BusinessCase.objects.filter(pk=row['case_id'], company_id=report.company_id).exists():
                raise serializers.ValidationError('REVENUE_CASE_COMPANY_MISMATCH')
        if structure.segments.filter(label=row['label']).exists():
            raise serializers.ValidationError('REVENUE_DUPLICATE_SEGMENT')
        RevenueSegment.objects.create(structure=structure, **row)
    if not valid_structure(structure):
        raise serializers.ValidationError('REVENUE_INVALID_BASIS_OR_SOURCE')
    return structure, True
