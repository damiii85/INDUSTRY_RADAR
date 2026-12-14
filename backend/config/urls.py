from django.urls import include, path

urlpatterns = [
    path("api/radar/", include("industry_radar.urls")),
    path("api/accounts/", include("accounts.urls")),
    path("api/benchmark/", include("benchmark.urls")),
    path("api/companies/", include("companies.urls")),
]
