from rest_framework import serializers
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from .models import Medicine, OpeningHours, Pharmacy, Reservation, Stock, StockHistory


class OpeningHoursSerializer(serializers.ModelSerializer):
    weekday_name = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = OpeningHours
        fields = ["weekday", "weekday_name", "opens_at", "closes_at", "is_closed"]


class PharmacySerializer(serializers.ModelSerializer):
    opening_hours = OpeningHoursSerializer(many=True, read_only=True)

    class Meta:
        model = Pharmacy
        fields = ["id", "name", "city", "address", "phone", "owner", "latitude", "longitude", "opening_hours"]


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
    pharmacy_open_now = serializers.SerializerMethodField()
    pharmacy_hours_today = serializers.SerializerMethodField()
    stock_is_stale = serializers.SerializerMethodField()
    medicine_name = serializers.CharField(source="medicine.name", read_only=True)
    medicine_strength = serializers.CharField(source="medicine.strength", read_only=True)

    class Meta:
        model = Stock
        fields = ["id", "pharmacy", "medicine", "quantity", "price", "updated_at", "last_confirmed_at", "stock_is_stale", "pharmacy_name", "pharmacy_city", "pharmacy_address", "pharmacy_phone", "pharmacy_latitude", "pharmacy_longitude", "pharmacy_open_now", "pharmacy_hours_today", "medicine_name", "medicine_strength", "distance_km"]
        read_only_fields = ["pharmacy"]

    def get_pharmacy_open_now(self, obj) -> bool | None:
        hours = self._hours_today(obj)
        if hours is None:
            return None
        current_time = timezone.localtime().time().replace(tzinfo=None)
        return not hours.is_closed and hours.opens_at <= current_time < hours.closes_at

    def get_pharmacy_hours_today(self, obj) -> str:
        hours = self._hours_today(obj)
        if hours is None:
            return "Hours not listed"
        if hours.is_closed:
            return "Closed today"
        return f"{hours.opens_at:%H:%M}–{hours.closes_at:%H:%M}"

    def get_stock_is_stale(self, obj) -> bool:
        age_days = int(getattr(settings, "STOCK_STALE_DAYS", 7))
        return obj.last_confirmed_at < timezone.now() - timedelta(days=age_days)

    @staticmethod
    def _hours_today(obj):
        weekday = timezone.localtime().weekday()
        return next((row for row in obj.pharmacy.opening_hours.all() if row.weekday == weekday), None)


class ReservationCreateSerializer(serializers.Serializer):
    stock = serializers.PrimaryKeyRelatedField(queryset=Stock.objects.all())
    quantity = serializers.IntegerField(min_value=1, max_value=25)
    patient_name = serializers.CharField(max_length=100, trim_whitespace=True)
    patient_phone = serializers.CharField(max_length=30, trim_whitespace=True)


class PublicReservationSerializer(serializers.ModelSerializer):
    pharmacy_name = serializers.CharField(source="stock.pharmacy.name", read_only=True)
    pharmacy_city = serializers.CharField(source="stock.pharmacy.city", read_only=True)
    medicine_name = serializers.CharField(source="stock.medicine.name", read_only=True)
    medicine_strength = serializers.CharField(source="stock.medicine.strength", read_only=True)

    class Meta:
        model = Reservation
        fields = ["pickup_code", "status", "quantity", "expires_at", "pharmacy_name", "pharmacy_city", "medicine_name", "medicine_strength"]


class PharmacyReservationSerializer(serializers.ModelSerializer):
    medicine_name = serializers.CharField(source="stock.medicine.name", read_only=True)
    medicine_strength = serializers.CharField(source="stock.medicine.strength", read_only=True)
    pharmacy_name = serializers.CharField(source="stock.pharmacy.name", read_only=True)

    class Meta:
        model = Reservation
        fields = ["id", "pickup_code", "status", "quantity", "patient_name", "patient_phone", "expires_at", "created_at", "updated_at", "medicine_name", "medicine_strength", "pharmacy_name"]


class ReservationActionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[Reservation.Status.CONFIRMED, Reservation.Status.REJECTED, Reservation.Status.COMPLETED])


class StockHistorySerializer(serializers.ModelSerializer):
    action_label = serializers.CharField(source="get_action_display", read_only=True)
    actor_username = serializers.CharField(source="actor.username", read_only=True, allow_null=True)

    class Meta:
        model = StockHistory
        fields = ["id", "action", "action_label", "pharmacy_name", "medicine_name", "medicine_strength", "quantity_after", "price_after", "actor_username", "recorded_at"]


class StockImportUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    pharmacy = serializers.IntegerField(required=False)


class StockImportResultSerializer(serializers.Serializer):
    created = serializers.IntegerField()
    updated = serializers.IntegerField()
    errors = serializers.ListField(child=serializers.DictField())
