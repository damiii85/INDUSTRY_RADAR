from django.urls import path

from .views import MemberAnalysisView, MemberRecommendationView
from .dart_comparison_views import DartStrategyView

app_name = 'benchmark'
urlpatterns = [
    path('strategy/', DartStrategyView.as_view(), name='dart-strategy'),
    path('me/analysis/', MemberAnalysisView.as_view(), name='member-analysis'),
    path('me/recommendations/', MemberRecommendationView.as_view(), name='member-recommendations'),
]
