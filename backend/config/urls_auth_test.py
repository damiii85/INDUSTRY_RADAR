"""Keep isolated authentication tests independent of analysis apps."""
from django.urls import include, path

urlpatterns = [path('api/accounts/', include('accounts.urls'))]
