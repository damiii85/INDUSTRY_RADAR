from django.urls import path

from industry_radar.views import CompanyReportsView
from .views import CompanyDetailView, CompanyListView

app_name = 'companies'
urlpatterns = [
    path('', CompanyListView.as_view(), name='list'),
    path('<int:pk>/', CompanyDetailView.as_view(), name='detail'),
    path('<int:pk>/reports/', CompanyReportsView.as_view(), name='reports'),
]
