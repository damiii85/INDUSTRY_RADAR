from django.db.models import Q
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny
from common.pagination import PublicPagination

from .models import Company
from .serializers import (
    CompanyDetailSerializer, CompanyQuerySerializer, CompanySerializer,
)
from .services import company_queryset


class CompanyListView(ListAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = CompanySerializer
    pagination_class = PublicPagination

    def get_queryset(self):
        query = CompanyQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        params = query.validated_data
        companies = company_queryset()
        if params['has_reports']:
            companies = companies.filter(
                businessreport__is_current=True, businessreport__is_withdrawn=False,
            ).distinct()
        if params['q']:
            companies = companies.filter(
                Q(name__icontains=params['q']) | Q(stock_code__icontains=params['q'])
                | Q(corp_code=params['q']),
            )
        if params['supported_only']:
            companies = companies.filter(is_supported=True)
        if params['industry']:
            companies = companies.filter(
                Q(industry_category=params['industry']) | Q(industry_code=params['industry']),
            )
        if 'year' in params:
            companies = companies.filter(
                businessreport__fiscal_year=params['year'],
                businessreport__is_current=True, businessreport__is_withdrawn=False,
            ).distinct()
        return companies

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data['filters'] = {
            'industries': list(Company.objects.exclude(
                industry_category='', industry_code='',
            ).values('industry_category', 'industry_code').distinct()),
            'years': list(Company.objects.filter(
                businessreport__is_current=True, businessreport__is_withdrawn=False,
            ).values_list('businessreport__fiscal_year', flat=True).distinct().order_by(
                '-businessreport__fiscal_year',
            )),
        }
        return response


class CompanyDetailView(RetrieveAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = CompanyDetailSerializer

    def get_queryset(self):
        return company_queryset()
