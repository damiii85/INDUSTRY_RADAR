from rest_framework import serializers

from accounts.serializers import StrictSerializer
from .models import Company
from .services import analysis_status


class CompanyQuerySerializer(StrictSerializer):
    q = serializers.CharField(max_length=100, allow_blank=True, default='')
    supported_only = serializers.BooleanField(default=False)
    has_reports = serializers.BooleanField(default=False)
    industry = serializers.CharField(max_length=40, allow_blank=True, default='')
    year = serializers.IntegerField(min_value=1900, max_value=9999, required=False)
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=50, default=20)


class CompanySuggestionQuerySerializer(StrictSerializer):
    q = serializers.CharField(max_length=100)


class CompanySerializer(serializers.ModelSerializer):
    analysis_status = serializers.SerializerMethodField()
    available_years = serializers.SerializerMethodField()
    collected_years = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            'id', 'corp_code', 'name', 'stock_code', 'industry_code',
            'industry_category', 'is_supported', 'analysis_status',
            'available_years', 'collected_years',
        ]

    def get_analysis_status(self, company):
        return analysis_status(company.public_reports)

    def get_available_years(self, company):
        return sorted({report.fiscal_year for report in company.public_reports
                       if report.public_ready}, reverse=True)

    def get_collected_years(self, company):
        return sorted({report.fiscal_year for report in company.public_reports}, reverse=True)


class CompanyDetailSerializer(CompanySerializer):
    profile = serializers.SerializerMethodField()

    class Meta(CompanySerializer.Meta):
        fields = CompanySerializer.Meta.fields + ['profile', 'profile_fetched_at']

    def get_profile(self, company):
        # Only public display fields; do not blindly publish arbitrary cached JSON.
        names = ('corp_name_eng', 'ceo_nm', 'hmpg_url', 'est_dt', 'acc_mt')
        return {key: company.profile[key] for key in names if key in company.profile}
