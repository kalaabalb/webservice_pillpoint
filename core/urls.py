from rest_framework.routers import DefaultRouter
from django.urls import path, include
from rest_framework.authtoken.views import obtain_auth_token
from .views import MedicineViewSet, MyReservationStatusView, MyReservationsView, MyStockHistoryView, PharmacyViewSet, ReservationCreateView, ReservationLookupView, StockCsvImportView, StockViewSet, medicine_suggestions, my_pharmacy, search_medicines

router = DefaultRouter()
router.register("pharmacies", PharmacyViewSet)
router.register("medicines", MedicineViewSet)
router.register("stock", StockViewSet)

urlpatterns = [
    path("search/", search_medicines, name="medicine-search"),
    path("search/suggestions/", medicine_suggestions, name="medicine-suggestions"),
    path("auth/token/", obtain_auth_token, name="api-token-auth"),
    path("my-pharmacy/", my_pharmacy, name="my-pharmacy"),
    path("reservations/", ReservationCreateView.as_view(), name="reservation-create"),
    path("reservations/<str:pickup_code>/", ReservationLookupView.as_view(), name="reservation-lookup"),
    path("my-reservations/", MyReservationsView.as_view(), name="my-reservations"),
    path("my-reservations/<int:reservation_id>/", MyReservationStatusView.as_view(), name="my-reservation-status"),
    path("my-stock-history/", MyStockHistoryView.as_view(), name="my-stock-history"),
    path("stock/import/", StockCsvImportView.as_view(), name="stock-import"),
    path("", include(router.urls)),
]
