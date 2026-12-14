from django.db.models import BooleanField, Case, Exists, OuterRef, Q, Value, When
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from common.pagination import PublicPagination

from accounts.serializers import StrictSerializer
from companies.models import Company
from companies.services import annotated_reports, analysis_status
from .models import BusinessReport


class ReportQuerySerializer(StrictSerializer):
    year = serializers.IntegerField(min_value=1900, max_value=9999, required=False)
    as_of = serializers.DateField(default=timezone.localdate)
    include_versions = serializers.BooleanField(default=False)
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=50, default=20)


class PublicReportSerializer(serializers.ModelSerializer):
    selected = serializers.BooleanField(read_only=True)
    analysis_status = serializers.SerializerMethodField()

    class Meta:
        model = BusinessReport
        fields = [
            'id', 'fiscal_year', 'period_end', 'rcept_no', 'filed_at',
            'filed_at_precision', 'report_name', 'is_correction', 'is_withdrawn',
            'selected', 'analysis_state', 'analysis_status', 'source_url',
        ]

    def get_analysis_status(self, report):
        return analysis_status([report])


class CompanyReportsView(ListAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = PublicReportSerializer
    pagination_class = PublicPagination

    def get_queryset(self):
        get_object_or_404(Company, pk=self.kwargs['pk'])
        query = ReportQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        # Select versions at the requested cutoff, never today's is_current flag.
        versions = annotated_reports().filter(
            company_id=self.kwargs['pk'], filed_at__date__lte=params['as_of'],
        )
        later = versions.filter(
            fiscal_year=OuterRef('fiscal_year'), report_type=OuterRef('report_type'),
        ).filter(
            Q(filed_at__gt=OuterRef('filed_at'))
            | Q(filed_at=OuterRef('filed_at'), rcept_no__gt=OuterRef('rcept_no'))
            | Q(filed_at=OuterRef('filed_at'), rcept_no=OuterRef('rcept_no'),
                pk__gt=OuterRef('pk')),
        )
        versions = versions.annotate(selected=Case(
            When(is_withdrawn=True, then=Value(False)),
            default=~Exists(later), output_field=BooleanField(),
        ))
        if 'year' in params:
            versions = versions.filter(fiscal_year=params['year'])
        if not params['include_versions']:
            versions = versions.filter(selected=True)
        return versions.order_by('-fiscal_year', '-filed_at', '-rcept_no', '-pk')
