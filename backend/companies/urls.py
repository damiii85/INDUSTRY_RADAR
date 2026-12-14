from django.urls import path

from industry_radar.views import CompanyReportsView
from industry_radar.revenue_views import CompanyRevenueView
from industry_radar.evidence_views import CompanyEvidenceView
from .views import CompanyDetailView, CompanyListView

app_name = 'companies'
urlpatterns = [
    path('', CompanyListView.as_view(), name='list'),
    path('<int:pk>/', CompanyDetailView.as_view(), name='detail'),
    path('<int:pk>/reports/', CompanyReportsView.as_view(), name='reports'),
    path('<int:pk>/revenue-structures/', CompanyRevenueView.as_view(), name='revenue-structures'),
    path('<int:pk>/research-evidence/', CompanyEvidenceView.as_view(), name='research-evidence'),
]
