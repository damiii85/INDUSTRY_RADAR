from django.urls import path

from .views import CsrfView, LoginView, LogoutView, MeView, RefreshView, SignupView
from .views import AnalysisTargetView, CompanyProfileView
from .social_views import SocialCallbackView, SocialProvidersView, SocialStartView
from .consent_views import MemberConsentView, PolicyView, SessionStatusView

app_name = "accounts"
urlpatterns = [
    path('policies/', PolicyView.as_view(), name='policies'),
    path('session-status/', SessionStatusView.as_view(), name='session-status'),
    path('me/consents/', MemberConsentView.as_view(), name='member-consents'),
    path('social/providers/', SocialProvidersView.as_view(), name='social-providers'),
    path('social/<str:provider>/start/', SocialStartView.as_view(), name='social-start'),
    path('<str:provider>/callback/', SocialCallbackView.as_view(), name='social-callback'),
    path("csrf/", CsrfView.as_view(), name="csrf"),
    path("signup/", SignupView.as_view(), name="signup"),
    path("login/", LoginView.as_view(), name="login"),
    path("token/refresh/", RefreshView.as_view(), name="refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
    path("me/company/", CompanyProfileView.as_view(), name="company-profile"),
    path("me/analysis-target/", AnalysisTargetView.as_view(), name="analysis-target"),
]
