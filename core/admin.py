from django.contrib import admin
from .models import Medicine, Pharmacy, Stock

@admin.register(Pharmacy)
class PharmacyAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "phone", "owner")
    list_filter = ("city",)
    search_fields = ("name", "city", "address")
    autocomplete_fields = ("owner",)
admin.site.register(Medicine)
admin.site.register(Stock)
