from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/cdrs/", include("apps.cdrs.urls")),
    path("api/reports/", include("apps.reports.urls")),
    path("api/alerts/", include("apps.alerts.urls")),
]
