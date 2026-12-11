from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/login/", RedirectView.as_view(url="/sign-in", permanent=False)),
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include("apps.core.urls")),
    path("api/", include("apps.profiles.urls")),
    path("api/", include("apps.alerts.urls")),
    path("api/", include("apps.opportunities.urls")),
    path("api/", include("apps.matching.urls")),
]
