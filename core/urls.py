from rest_framework.routers import DefaultRouter
from django.urls import path, include
from .views import MedicineViewSet, PharmacyViewSet, StockViewSet, search_medicines

router = DefaultRouter()
router.register("pharmacies", PharmacyViewSet)
router.register("medicines", MedicineViewSet)
router.register("stock", StockViewSet)

urlpatterns = [path("search/", search_medicines, name="medicine-search"), path("", include(router.urls))]
