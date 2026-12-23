from rest_framework import serializers
from .models import Medicine, Pharmacy, Stock


class PharmacySerializer(serializers.ModelSerializer):
    class Meta:
        model = Pharmacy
        fields = ["id", "name", "city", "address", "phone", "owner", "latitude", "longitude"]


class MedicineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Medicine
        fields = "__all__"


class StockSerializer(serializers.ModelSerializer):
    pharmacy_name = serializers.CharField(source="pharmacy.name", read_only=True)
    pharmacy_city = serializers.CharField(source="pharmacy.city", read_only=True)
    pharmacy_address = serializers.CharField(source="pharmacy.address", read_only=True)
    pharmacy_phone = serializers.CharField(source="pharmacy.phone", read_only=True)
    pharmacy_latitude = serializers.FloatField(source="pharmacy.latitude", read_only=True)
    pharmacy_longitude = serializers.FloatField(source="pharmacy.longitude", read_only=True)
    distance_km = serializers.FloatField(read_only=True, required=False, allow_null=True)
    medicine_name = serializers.CharField(source="medicine.name", read_only=True)
    medicine_strength = serializers.CharField(source="medicine.strength", read_only=True)

    class Meta:
        model = Stock
        fields = ["id", "pharmacy", "medicine", "quantity", "price", "updated_at", "pharmacy_name", "pharmacy_city", "pharmacy_address", "pharmacy_phone", "pharmacy_latitude", "pharmacy_longitude", "medicine_name", "medicine_strength", "distance_km"]
        read_only_fields = ["pharmacy"]
