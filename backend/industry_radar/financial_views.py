from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers import StrictSerializer
from companies.models import Company
from .financials import financial_metrics, intact_financial_snapshot
from .models import BusinessReport, CompanyFinancialSnapshot
from .operating_facts import report_operations
from .report_selection import selected_report_ids


class FinancialQuery(StrictSerializer):
    year = serializers.IntegerField(min_value=2015, max_value=9999, required=False)
    period = serializers.ChoiceField(choices=['annual'], default='annual')
    scope = serializers.ChoiceField(choices=['CFS', 'OFS'], required=False)
    as_of = serializers.DateField(default=timezone.localdate)

    def validate_as_of(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError('미래 기준일은 사용할 수 없습니다.')
        return value


class CompanyFinancialView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, pk):
        company = get_object_or_404(Company, pk=pk)
        query = FinancialQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        as_of = params['as_of']
        reports = BusinessReport.objects.filter(
            pk__in=selected_report_ids(as_of), company=company, report_type__in=['A001', 'AUDIT'],
        ).order_by('-fiscal_year', '-pk')
        if 'year' in params:
            reports = reports.filter(fiscal_year=params['year'])
        report = reports.first()
        snapshots = CompanyFinancialSnapshot.objects.filter(report=report).select_related(
            'report',
        ).order_by('scope', 'pk')
        available_scopes = list(snapshots.values_list('scope', flat=True))
        if 'scope' in params:
            snapshots = snapshots.filter(scope=params['scope'])
        snapshot = snapshots.first()
        metrics = None
        history = []
        if snapshot and intact_financial_snapshot(snapshot):
            metrics = financial_metrics(snapshot, as_of)
            series = CompanyFinancialSnapshot.objects.filter(
                report_id__in=selected_report_ids(as_of), report__company=company,
                report__report_type__in=['A001', 'AUDIT'],
                report__fiscal_year__range=(report.fiscal_year - 4, report.fiscal_year),
                scope=snapshot.scope, currency=snapshot.currency,
            ).select_related('report').order_by('report__fiscal_year')
            history = [
                {'fiscal_year': item.report.fiscal_year,
                 'revenue': item.accounts['revenue']['current'], 'url': item.report.source_url}
                for item in series if intact_financial_snapshot(item)
            ]
        operations = report_operations(report) if report else []
        return Response({
            'company_id': pk, 'as_of': as_of.isoformat(), 'period': 'annual',
            'fiscal_year': report.fiscal_year if report else params.get('year'),
            'status': 'ready' if metrics or operations else 'data_pending',
            'financial_metrics': metrics, 'available_scopes': available_scopes,
            'history': history, 'operations': operations,
        })

