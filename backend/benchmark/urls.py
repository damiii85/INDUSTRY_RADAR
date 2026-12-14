from django.urls import path

from .views import MemberAnalysisView

app_name = 'benchmark'
urlpatterns = [
    path('me/analysis/', MemberAnalysisView.as_view(), name='member-analysis'),
]
