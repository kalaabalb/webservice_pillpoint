"""Create repeatable, fictional Bahir Dar data for a private demonstration."""
from decimal import Decimal
from datetime import time
import getpass
import os
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from core.models import Medicine, OpeningHours, Pharmacy, Stock


PHARMACIES = [
    {"username": "demo_blue_nile", "password_env": "PILLPOINT_BLUE_NILE_PASSWORD", "name": "Blue Nile Community Pharmacy", "address": "Fictional Demo Address, Kebele 03", "phone": "+251911000301", "latitude": 11.593, "longitude": 37.390},
    {"username": "demo_lakeview", "password_env": "PILLPOINT_LAKEVIEW_PASSWORD", "name": "Lakeview Family Pharmacy", "address": "Fictional Demo Address, Kebele 06", "phone": "+251911000602", "latitude": 11.600, "longitude": 37.374},
    {"username": "demo_tana", "password_env": "PILLPOINT_TANA_PASSWORD", "name": "Tana Wellness Pharmacy", "address": "Fictional Demo Address, Kebele 11", "phone": "+251911001103", "latitude": 11.586, "longitude": 37.365},
]

MEDICINES = [
    ("Paracetamol", "500 mg", "Pain and fever relief"),
    ("Amoxicillin", "500 mg", "Antibiotic; use only as prescribed"),
    ("Ibuprofen", "400 mg", "Pain and inflammation relief"),
    ("Cetirizine", "10 mg", "Allergy relief"),
    ("Oral rehydration salts", "1 sachet", "Oral rehydration solution mix"),
    ("Metformin", "500 mg", "Diabetes medicine; use as prescribed"),
]


class Command(BaseCommand):
    help = "Create fictional Bahir Dar pharmacies, demo accounts, medicines, and stock."

    def password(self, prompt, environment_name):
        value = os.getenv(environment_name)
        if value:
            return value
        if not self.stdin.isatty():
            raise CommandError(f"Set {environment_name} or run this command in a terminal to enter the password privately.")
        value = getpass.getpass(f"{prompt}: ")
        if not value:
            raise CommandError("Passwords cannot be empty.")
        return value

    def handle(self, *args, **options):
        User = get_user_model()
        admin_password = self.password("Password for demo_admin", "PILLPOINT_ADMIN_PASSWORD")
        pharmacy_passwords = {
            row["username"]: self.password(f"Password for {row['username']}", row["password_env"])
            for row in PHARMACIES
        }
        admin, _ = User.objects.get_or_create(username="demo_admin", defaults={"email": "demo-admin@example.test"})
        admin.is_staff = True
        admin.is_superuser = True
        admin.email = "demo-admin@example.test"
        admin.set_password(admin_password)
        admin.save()

        pharmacy_records = []
        for record in PHARMACIES:
            user, _ = User.objects.get_or_create(username=record["username"], defaults={"email": f"{record['username']}@example.test"})
            user.is_staff = False
            user.is_superuser = False
            user.email = f"{record['username']}@example.test"
            user.set_password(pharmacy_passwords[record["username"]])
            user.save()
            pharmacy, _ = Pharmacy.objects.update_or_create(
                name=record["name"], city="Bahir Dar",
                defaults={"address": record["address"], "phone": record["phone"], "latitude": record["latitude"], "longitude": record["longitude"], "owner": user},
            )
            pharmacy_records.append(pharmacy)
            for weekday in range(7):
                OpeningHours.objects.update_or_create(
                    pharmacy=pharmacy,
                    weekday=weekday,
                    defaults={"opens_at": time(9, 0), "closes_at": time(20, 0) if weekday < 6 else time(18, 0), "is_closed": False},
                )

        medicines = []
        for name, strength, description in MEDICINES:
            medicine, _ = Medicine.objects.update_or_create(name=name, strength=strength, defaults={"description": description})
            medicines.append(medicine)

        quantities = [
            [18, 9, 4, 12, 20, 7],
            [6, 0, 14, 3, 11, 5],
            [25, 8, 0, 16, 5, 10],
        ]
        prices = [
            [Decimal("24.00"), Decimal("95.00"), Decimal("38.00"), Decimal("22.00"), Decimal("15.00"), Decimal("42.00")],
            [Decimal("21.50"), Decimal("102.00"), Decimal("35.00"), Decimal("24.00"), Decimal("14.00"), Decimal("39.00")],
            [Decimal("26.00"), Decimal("98.00"), Decimal("41.00"), Decimal("20.00"), Decimal("16.00"), Decimal("44.00")],
        ]
        for pharmacy_index, pharmacy in enumerate(pharmacy_records):
            for medicine_index, medicine in enumerate(medicines):
                Stock.objects.update_or_create(
                    pharmacy=pharmacy,
                    medicine=medicine,
                    defaults={"quantity": quantities[pharmacy_index][medicine_index], "price": prices[pharmacy_index][medicine_index]},
                )

        self.stdout.write(self.style.SUCCESS("Created or updated fictional PillPoint demo data for Bahir Dar."))
        self.stdout.write("Admin account ready: demo_admin (password read privately).")
        for record in PHARMACIES:
            self.stdout.write(f"Pharmacy account ready: {record['username']} (password read privately).")
