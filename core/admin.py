from django.contrib import admin
from .models import Medicine, Pharmacy, Stock

admin.site.register(Pharmacy)
admin.site.register(Medicine)
admin.site.register(Stock)
