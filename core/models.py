from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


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


class OpeningHours(models.Model):
    WEEKDAYS = [(0, "Monday"), (1, "Tuesday"), (2, "Wednesday"), (3, "Thursday"), (4, "Friday"), (5, "Saturday"), (6, "Sunday")]
    pharmacy = models.ForeignKey(Pharmacy, on_delete=models.CASCADE, related_name="opening_hours")
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS)
    opens_at = models.TimeField(null=True, blank=True)
    closes_at = models.TimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        ordering = ["weekday"]
        constraints = [models.UniqueConstraint(fields=["pharmacy", "weekday"], name="unique_pharmacy_opening_day")]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.is_closed:
            self.opens_at = None
            self.closes_at = None
        elif self.opens_at is None or self.closes_at is None or self.opens_at >= self.closes_at:
            raise ValidationError("Open hours need a start time before the closing time.")

    def __str__(self):
        day = self.get_weekday_display()
        return f"{self.pharmacy.name}: {day} closed" if self.is_closed else f"{self.pharmacy.name}: {day} {self.opens_at:%H:%M}–{self.closes_at:%H:%M}"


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
    last_confirmed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pharmacy", "medicine"], name="unique_pharmacy_medicine_stock"),
            models.CheckConstraint(condition=models.Q(quantity__gte=0), name="stock_quantity_nonnegative"),
            models.CheckConstraint(condition=models.Q(price__gt=0), name="stock_price_positive"),
        ]

    def __str__(self):
        return f"{self.medicine} at {self.pharmacy}"


class StockHistory(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "Created"
        UPDATED = "updated", "Updated"
        DELETED = "deleted", "Deleted"
        RESERVED = "reserved", "Reserved"
        RELEASED = "released", "Reservation released"
        IMPORTED = "imported", "CSV imported"

    stock = models.ForeignKey(Stock, null=True, blank=True, on_delete=models.SET_NULL, related_name="history")
    pharmacy = models.ForeignKey(Pharmacy, null=True, blank=True, on_delete=models.SET_NULL, related_name="stock_history")
    medicine = models.ForeignKey(Medicine, null=True, blank=True, on_delete=models.SET_NULL, related_name="stock_history")
    pharmacy_name = models.CharField(max_length=150)
    medicine_name = models.CharField(max_length=150)
    medicine_strength = models.CharField(max_length=80)
    action = models.CharField(max_length=16, choices=Action.choices)
    quantity_after = models.PositiveIntegerField()
    price_after = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="pillpoint_stock_changes")
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-recorded_at", "-id"]

    def __str__(self):
        return f"{self.action}: {self.medicine_name} at {self.pharmacy_name}"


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
