from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers import StrictSerializer
from companies.models import Company
from .models import RevenueStructure
from .report_selection import selected_report_ids
from .revenue import compare_structures, structure_output, valid_structure


class RevenueQuery(StrictSerializer):
    as_of = serializers.DateField(default=timezone.localdate)
    from_year = serializers.IntegerField(default=2021, min_value=1900, max_value=9999)
    to_year = serializers.IntegerField(default=2025, min_value=1900, max_value=9999)

    def validate(self, attrs):
        if attrs['from_year'] > attrs['to_year'] or attrs['to_year'] - attrs['from_year'] > 9:
            raise serializers.ValidationError('사업연도 범위는 순서대로 최대 10개년입니다.')
        if attrs['as_of'] > timezone.localdate():
            raise serializers.ValidationError('미래 기준일은 사용할 수 없습니다.')
        return attrs


class CompanyRevenueView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        company = get_object_or_404(Company, pk=pk)
        query = RevenueQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        rows = RevenueStructure.objects.filter(
            report__company=company, review_status='approved',
            report_id__in=selected_report_ids(params['as_of']),
            report__fiscal_year__range=(params['from_year'], params['to_year']),
        ).select_related('report').prefetch_related('segments__case').order_by('period_end', 'pk')
        valid = [row for row in rows if valid_structure(row)]
        # Keep accounting/product/geography bases separate; never join by display label.
        groups = {}
        for row in valid:
            key = (row.period_kind, row.accounting_scope, row.accounting_basis,
                   row.classification_basis, row.currency)
            groups.setdefault(key, []).append(row)
        comparisons = []
        for group in groups.values():
            for before, after in zip(group, group[1:]):
                comparisons.append({'before_id': before.pk, 'after_id': after.pk,
                                    **compare_structures(before, after)})
        return Response({'company_id': pk, 'as_of': params['as_of'].isoformat(),
                         'status': 'ready' if valid else 'data_pending',
                         'results': [structure_output(row) for row in valid],
                         'comparisons': comparisons,
                         'warning': '매출 증가는 특정 신사업의 인과 효과나 성공 확률이 아닙니다.'})
