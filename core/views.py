from django.db import IntegrityError, transaction
from django.db.models import F
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import api_view
from rest_framework.response import Response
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


class PharmacyViewSet(FriendlyModelViewSet):
    queryset = Pharmacy.objects.all().order_by("id")
    serializer_class = PharmacySerializer


class MedicineViewSet(FriendlyModelViewSet):
    queryset = Medicine.objects.all().order_by("id")
    serializer_class = MedicineSerializer


class StockViewSet(FriendlyModelViewSet):
    queryset = Stock.objects.select_related("pharmacy", "medicine").all().order_by("id")
    serializer_class = StockSerializer


@api_view(["GET"])
def search_medicines(request):
    medicine = request.query_params.get("medicine", "").strip()
    city = request.query_params.get("city", "").strip()
    if not medicine:
        return Response({"medicine": ["This query parameter is required."]}, status=status.HTTP_400_BAD_REQUEST)
    matches = Stock.objects.filter(quantity__gt=0, medicine__name__icontains=medicine)
    if city:
        matches = matches.filter(pharmacy__city__icontains=city)
    direction = request.query_params.get("sort", "price")
    ordering = "-price" if direction == "-price" else "price"
    matches = matches.select_related("pharmacy", "medicine").order_by(ordering, "id")
    return Response(StockSerializer(matches, many=True).data)
