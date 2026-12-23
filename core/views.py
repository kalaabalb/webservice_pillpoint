import math
from django.db import IntegrityError, transaction
from django.db.models import F
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from .models import Medicine, Pharmacy, Stock
from .serializers import MedicineSerializer, PharmacySerializer, StockSerializer


class FriendlyModelViewSet(viewsets.ModelViewSet):
    """Convert database uniqueness errors into useful HTTP 400 responses."""
    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as error:
            raise serializers.ValidationError({"non_field_errors": ["This record conflicts with an existing record."]}) from error

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as error:
            raise serializers.ValidationError({"non_field_errors": ["This update conflicts with an existing record."]}) from error


class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or bool(request.user and request.user.is_staff)


class PharmacyViewSet(FriendlyModelViewSet):
    queryset = Pharmacy.objects.all().order_by("id")
    serializer_class = PharmacySerializer
    permission_classes = [IsAdminOrReadOnly]


class MedicineViewSet(FriendlyModelViewSet):
    queryset = Medicine.objects.all().order_by("id")
    serializer_class = MedicineSerializer
    permission_classes = [IsAdminOrReadOnly]


class StockViewSet(FriendlyModelViewSet):
    queryset = Stock.objects.select_related("pharmacy", "medicine").all().order_by("id")
    serializer_class = StockSerializer

    def get_queryset(self):
        rows = super().get_queryset()
        user = self.request.user
        if self.action == "list" and user.is_authenticated and not user.is_staff and hasattr(user, "pharmacy"):
            return rows.filter(pharmacy=user.pharmacy)
        return rows

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        return [StockOwnerOrAdmin()]

    def perform_create(self, serializer):
        if self.request.user.is_staff:
            pharmacy_id = self.request.data.get("pharmacy")
            if not pharmacy_id:
                raise serializers.ValidationError({"pharmacy": ["An admin must provide a pharmacy ID."]})
            try:
                pharmacy = Pharmacy.objects.get(pk=pharmacy_id)
            except (Pharmacy.DoesNotExist, ValueError, TypeError) as error:
                raise serializers.ValidationError({"pharmacy": ["Choose an existing pharmacy."]}) from error
        else:
            pharmacy = self.request.user.pharmacy
        try:
            with transaction.atomic():
                serializer.save(pharmacy=pharmacy)
        except IntegrityError as error:
            raise serializers.ValidationError({"non_field_errors": ["This pharmacy already has a stock record for that medicine."]}) from error


class StockOwnerOrAdmin(permissions.BasePermission):
    message = "You can only manage stock belonging to your pharmacy."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.is_staff or hasattr(request.user, "pharmacy")

    def has_object_permission(self, request, view, obj):
        return request.user.is_staff or obj.pharmacy_id == request.user.pharmacy.id


@extend_schema(responses={200: PharmacySerializer, 401: OpenApiResponse(description="A valid pharmacy token is required."), 404: OpenApiResponse(description="Account is not linked to a pharmacy.")})
@api_view(["GET"])
@permission_classes([permissions.IsAuthenticated])
def my_pharmacy(request):
    if not hasattr(request.user, "pharmacy"):
        return Response({"detail": "This account is not linked to a pharmacy."}, status=status.HTTP_404_NOT_FOUND)
    return Response(PharmacySerializer(request.user.pharmacy).data)


@extend_schema(
    parameters=[
        OpenApiParameter("medicine", str, OpenApiParameter.QUERY, required=True, description="Part of the medicine name."),
        OpenApiParameter("city", str, OpenApiParameter.QUERY, required=False, description="Optional city filter."),
        OpenApiParameter("sort", str, OpenApiParameter.QUERY, required=False, enum=["price", "-price", "distance"]),
        OpenApiParameter("latitude", float, OpenApiParameter.QUERY, required=False),
        OpenApiParameter("longitude", float, OpenApiParameter.QUERY, required=False),
    ],
    responses={200: StockSerializer(many=True), 400: OpenApiResponse(description="Medicine or valid location parameters are required.")},
)
@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def search_medicines(request):
    medicine = request.query_params.get("medicine", "").strip()
    city = request.query_params.get("city", "").strip()
    if not medicine:
        return Response({"medicine": ["This query parameter is required."]}, status=status.HTTP_400_BAD_REQUEST)
    matches = Stock.objects.filter(quantity__gt=0, medicine__name__icontains=medicine)
    if city:
        matches = matches.filter(pharmacy__city__icontains=city)
    direction = request.query_params.get("sort", "price")
    matches = matches.select_related("pharmacy", "medicine")
    if direction in ("distance", "near"):
        try:
            latitude = float(request.query_params["latitude"])
            longitude = float(request.query_params["longitude"])
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return Response({"location": ["Valid latitude and longitude are required for distance sorting."]}, status=status.HTTP_400_BAD_REQUEST)

        def distance_km(row):
            if row.pharmacy.latitude is None or row.pharmacy.longitude is None:
                return float("inf")
            lat1, lon1, lat2, lon2 = map(math.radians, (latitude, longitude, row.pharmacy.latitude, row.pharmacy.longitude))
            lat_delta, lon_delta = lat2 - lat1, lon2 - lon1
            value = math.sin(lat_delta / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(lon_delta / 2) ** 2
            return 6371 * 2 * math.asin(math.sqrt(value))

        rows = list(matches.order_by("price", "id"))
        rows.sort(key=lambda row: (distance_km(row), row.id))
        results = StockSerializer(rows, many=True).data
        for row, result in zip(rows, results):
            distance = distance_km(row)
            result["distance_km"] = round(distance, 1) if math.isfinite(distance) else None
        return Response(results)
    ordering = "-price" if direction == "-price" else "price"
    return Response(StockSerializer(matches.order_by(ordering, "id"), many=True).data)
