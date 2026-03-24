from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CDRViewSet

router = DefaultRouter()
router.register(r"", CDRViewSet, basename="cdr")

urlpatterns = [
    path("", include(router.urls)),
]
