from rest_framework.routers import DefaultRouter
from django.urls import path, include
from rest_framework.authtoken.views import obtain_auth_token
from .views import MedicineViewSet, PharmacyViewSet, StockViewSet, my_pharmacy, search_medicines

router = DefaultRouter()
router.register("pharmacies", PharmacyViewSet)
router.register("medicines", MedicineViewSet)
router.register("stock", StockViewSet)

urlpatterns = [
    path("search/", search_medicines, name="medicine-search"),
    path("auth/token/", obtain_auth_token, name="api-token-auth"),
    path("my-pharmacy/", my_pharmacy, name="my-pharmacy"),
    path("", include(router.urls)),
]
