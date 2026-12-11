from django.urls import path

from .views import CsrfView, LoginView, LogoutView, MeView, RefreshView, SignupView

app_name = "accounts"
urlpatterns = [
    path("csrf/", CsrfView.as_view(), name="csrf"),
    path("signup/", SignupView.as_view(), name="signup"),
    path("login/", LoginView.as_view(), name="login"),
    path("token/refresh/", RefreshView.as_view(), name="refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
]
