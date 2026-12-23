from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Pharmacy(models.Model):
    name = models.CharField(max_length=150)
    city = models.CharField(max_length=100)
    address = models.CharField(max_length=255)
    phone = models.CharField(max_length=30)
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="pharmacy")
    latitude = models.FloatField(null=True, blank=True, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.FloatField(null=True, blank=True, validators=[MinValueValidator(-180), MaxValueValidator(180)])

    def __str__(self):
        return f"{self.name} ({self.city})"


class Medicine(models.Model):
    name = models.CharField(max_length=150)
    strength = models.CharField(max_length=80)
    description = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "strength"], name="unique_medicine_name_strength")]

    def __str__(self):
        return f"{self.name} {self.strength}"


class Stock(models.Model):
    pharmacy = models.ForeignKey(Pharmacy, on_delete=models.CASCADE, related_name="stock")
    medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE, related_name="stock")
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(0)])
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pharmacy", "medicine"], name="unique_pharmacy_medicine_stock"),
            models.CheckConstraint(condition=models.Q(quantity__gte=0), name="stock_quantity_nonnegative"),
            models.CheckConstraint(condition=models.Q(price__gt=0), name="stock_price_positive"),
        ]

    def __str__(self):
        return f"{self.medicine} at {self.pharmacy}"


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        REJECTED = "rejected", "Rejected"
        COMPLETED = "completed", "Completed"
        EXPIRED = "expired", "Expired"

    stock = models.ForeignKey(Stock, on_delete=models.PROTECT, related_name="reservations")
    patient_name = models.CharField(max_length=100)
    patient_phone = models.CharField(max_length=30)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    pickup_code = models.CharField(max_length=12, unique=True, db_index=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "expires_at"], name="reservation_expiry_idx")]

    def __str__(self):
        return f"{self.pickup_code} — {self.stock.medicine} ({self.status})"
