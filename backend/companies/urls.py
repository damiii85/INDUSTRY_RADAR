from django.urls import path

from benchmark.dart_comparison_views import DartComparisonView
from industry_radar.views import CompanyReportsView
from industry_radar.revenue_views import CompanyRevenueView
from industry_radar.evidence_views import CompanyEvidenceView
from industry_radar.financial_views import CompanyFinancialView
from .views import CompanyDetailView, CompanyListView, CompanySuggestionView

app_name = 'companies'
urlpatterns = [
    path('', CompanyListView.as_view(), name='list'),
    path('suggestions/', CompanySuggestionView.as_view(), name='suggestions'),
    path('compare/', DartComparisonView.as_view(), name='compare'),
    path('<int:pk>/', CompanyDetailView.as_view(), name='detail'),
    path('<int:pk>/reports/', CompanyReportsView.as_view(), name='reports'),
    path('<int:pk>/revenue-structures/', CompanyRevenueView.as_view(), name='revenue-structures'),
    path('<int:pk>/financials/', CompanyFinancialView.as_view(), name='financials'),
    path('<int:pk>/research-evidence/', CompanyEvidenceView.as_view(), name='research-evidence'),
]
