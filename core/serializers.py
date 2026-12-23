from rest_framework import serializers
from .models import Medicine, Pharmacy, Stock


class PharmacySerializer(serializers.ModelSerializer):
    class Meta:
        model = Pharmacy
        fields = "__all__"


class MedicineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Medicine
        fields = "__all__"


class StockSerializer(serializers.ModelSerializer):
    pharmacy_name = serializers.CharField(source="pharmacy.name", read_only=True)
    pharmacy_city = serializers.CharField(source="pharmacy.city", read_only=True)
    medicine_name = serializers.CharField(source="medicine.name", read_only=True)
    medicine_strength = serializers.CharField(source="medicine.strength", read_only=True)

    class Meta:
        model = Stock
        fields = ["id", "pharmacy", "medicine", "quantity", "price", "updated_at", "pharmacy_name", "pharmacy_city", "medicine_name", "medicine_strength"]
