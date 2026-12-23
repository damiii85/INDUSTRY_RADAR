from django.db.models import Q
from django.core.cache import cache
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from common.pagination import PublicPagination

from .models import Company
from .serializers import (
    CompanyDetailSerializer, CompanyQuerySerializer, CompanySerializer,
    CompanySuggestionQuerySerializer,
)
from .services import company_queryset, discovery_filters, rank_company_search
from .industries import DIVISIONS, UNKNOWN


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
            companies = companies.filter(has_current_report=True)
        if params['q']:
            companies = rank_company_search(companies, params['q'])
        if params['supported_only']:
            companies = companies.filter(is_supported=True)
        if params['industry']:
            companies = companies.filter(
                Q(industry_category=params['industry']) | Q(industry_code=params['industry']),
            )
        if params['industry_group'] == UNKNOWN:
            # Malformed/unsupported codes stay visible instead of being guessed.
            companies = companies.exclude(industry_code__regex=(
                r'^(' + '|'.join(DIVISIONS) + r')[0-9]{0,3}$'
            ))
        elif params['industry_group']:
            companies = companies.filter(
                industry_code__startswith=params['industry_group'],
                industry_code__regex=r'^[0-9]{2,5}$',
            )
        if not params['q'] and params['ordering'] == 'name':
            companies = companies.order_by('name', 'corp_code')
        if 'year' in params:
            companies = companies.filter(
                businessreport__fiscal_year=params['year'],
                businessreport__is_current=True, businessreport__is_withdrawn=False,
            ).distinct()
        return companies

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        filters = cache.get('company-discovery-filters-v1')
        if filters is None:
            filters = self.filter_metadata()
            cache.set('company-discovery-filters-v1', filters, timeout=30)
        response.data['filters'] = filters
        return response

    def filter_metadata(self):
        return {
            **discovery_filters(),
            'industries': list(Company.objects.exclude(
                industry_category='', industry_code='',
            ).values('industry_category', 'industry_code').distinct()),
            'years': list(Company.objects.filter(
                businessreport__is_current=True, businessreport__is_withdrawn=False,
            ).values_list('businessreport__fiscal_year', flat=True).distinct().order_by(
                '-businessreport__fiscal_year',
            )),
        }


class CompanySuggestionView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        query = CompanySuggestionQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        companies = rank_company_search(
            Company.objects.all(), query.validated_data['q'], suggestions=True,
        )
        return Response({'results': list(companies.values('id', 'name', 'stock_code', 'corp_code')[:6])})


class CompanyDetailView(RetrieveAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = CompanyDetailSerializer

    def get_queryset(self):
        return company_queryset()
