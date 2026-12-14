from django.urls import path

from .views import MemberAnalysisView, MemberRecommendationView

app_name = 'benchmark'
urlpatterns = [
    path('me/analysis/', MemberAnalysisView.as_view(), name='member-analysis'),
    path('me/recommendations/', MemberRecommendationView.as_view(), name='member-recommendations'),
]
