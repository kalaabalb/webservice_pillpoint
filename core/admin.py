from django.contrib import admin
from .models import Medicine, OpeningHours, Pharmacy, Reservation, Stock


class OpeningHoursInline(admin.TabularInline):
    model = OpeningHours
    extra = 0


@admin.register(Pharmacy)
class PharmacyAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "phone", "owner")
    list_filter = ("city",)
    search_fields = ("name", "city", "address")
    autocomplete_fields = ("owner",)
    inlines = [OpeningHoursInline]
admin.site.register(Medicine)
admin.site.register(Stock)


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("pickup_code", "stock", "quantity", "status", "expires_at", "created_at")
    list_filter = ("status",)
    search_fields = ("pickup_code", "patient_name", "patient_phone", "stock__medicine__name", "stock__pharmacy__name")
    readonly_fields = ("pickup_code", "created_at", "updated_at")
