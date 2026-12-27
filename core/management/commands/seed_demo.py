"""Create repeatable, clearly fictional PillPoint demonstration data."""
from datetime import time
from decimal import Decimal
import getpass
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core.models import Medicine, OpeningHours, Pharmacy, Stock


# The locations, names, addresses, phone numbers, and availability below are
# invented for classroom demos. Only the first three pharmacies have login
# accounts; the other records are public search examples.
PHARMACIES = [
    {"username": "demo_blue_nile", "password_env": "PILLPOINT_BLUE_NILE_PASSWORD", "name": "Blue Nile Community Pharmacy", "city": "Bahir Dar", "address": "Fictional Demo Address, Kebele 03", "phone": "+251900000101", "latitude": 11.593, "longitude": 37.390},
    {"username": "demo_lakeview", "password_env": "PILLPOINT_LAKEVIEW_PASSWORD", "name": "Lakeview Family Pharmacy", "city": "Bahir Dar", "address": "Fictional Demo Address, Kebele 06", "phone": "+251900000102", "latitude": 11.600, "longitude": 37.374},
    {"username": "demo_tana", "password_env": "PILLPOINT_TANA_PASSWORD", "name": "Tana Wellness Pharmacy", "city": "Bahir Dar", "address": "Fictional Demo Address, Kebele 11", "phone": "+251900000103", "latitude": 11.586, "longitude": 37.365},
    {"name": "Bole Corner Pharmacy", "city": "Addis Ababa", "address": "Fictional Demo Address, Bole", "phone": "+251900000104", "latitude": 8.996, "longitude": 38.785},
    {"name": "Entoto Family Pharmacy", "city": "Addis Ababa", "address": "Fictional Demo Address, Arada", "phone": "+251900000105", "latitude": 9.035, "longitude": 38.761},
    {"name": "Green Addis Pharmacy", "city": "Addis Ababa", "address": "Fictional Demo Address, Kazanchis", "phone": "+251900000106", "latitude": 9.012, "longitude": 38.757},
    {"name": "Gondar Castle Pharmacy", "city": "Gondar", "address": "Fictional Demo Address, Azezo", "phone": "+251900000107", "latitude": 12.603, "longitude": 37.452},
    {"name": "Simien Care Pharmacy", "city": "Gondar", "address": "Fictional Demo Address, Maraki", "phone": "+251900000108", "latitude": 12.610, "longitude": 37.468},
    {"name": "Royal Enclosure Pharmacy", "city": "Gondar", "address": "Fictional Demo Address, Piyassa", "phone": "+251900000109", "latitude": 12.598, "longitude": 37.461},
    {"name": "Hawassa Lake Pharmacy", "city": "Hawassa", "address": "Fictional Demo Address, Tabor", "phone": "+251900000110", "latitude": 7.050, "longitude": 38.477},
    {"name": "Sidama Wellness Pharmacy", "city": "Hawassa", "address": "Fictional Demo Address, Piazza", "phone": "+251900000111", "latitude": 7.062, "longitude": 38.481},
    {"name": "Rift Valley Family Pharmacy", "city": "Hawassa", "address": "Fictional Demo Address, Misrak", "phone": "+251900000112", "latitude": 7.044, "longitude": 38.492},
    {"name": "Mekelle Cross Pharmacy", "city": "Mekelle", "address": "Fictional Demo Address, Hawelti", "phone": "+251900000113", "latitude": 13.496, "longitude": 39.476},
    {"name": "Tigray Family Pharmacy", "city": "Mekelle", "address": "Fictional Demo Address, Ayder", "phone": "+251900000114", "latitude": 13.508, "longitude": 39.481},
    {"name": "Mekelle Central Pharmacy", "city": "Mekelle", "address": "Fictional Demo Address, Adi Haki", "phone": "+251900000115", "latitude": 13.489, "longitude": 39.469},
]

# Prices are fictional ETB examples. This list contains common generic names
# and pack strengths for search demonstrations, not prescribing guidance.
MEDICINES = [
    ("Paracetamol", "500 mg", "Generic tablet pack; demo listing"),
    ("Paracetamol", "1 g", "Generic tablet pack; demo listing"),
    ("Paracetamol", "120 mg/5 mL", "Generic oral liquid; demo listing"),
    ("Amoxicillin", "250 mg", "Generic capsule pack; use only as prescribed"),
    ("Amoxicillin", "500 mg", "Generic capsule pack; use only as prescribed"),
    ("Amoxicillin", "250 mg/5 mL", "Generic oral suspension; use only as prescribed"),
    ("Ibuprofen", "200 mg", "Generic tablet pack; demo listing"),
    ("Ibuprofen", "400 mg", "Generic tablet pack; demo listing"),
    ("Cetirizine", "10 mg", "Generic tablet pack; demo listing"),
    ("Cetirizine", "5 mg/5 mL", "Generic oral liquid; demo listing"),
    ("Oral rehydration salts", "1 sachet", "Generic sachet; demo listing"),
    ("Metformin", "500 mg", "Generic tablet pack; use only as prescribed"),
    ("Metformin", "850 mg", "Generic tablet pack; use only as prescribed"),
    ("Omeprazole", "20 mg", "Generic capsule pack; demo listing"),
    ("Omeprazole", "40 mg", "Generic capsule pack; demo listing"),
    ("Azithromycin", "250 mg", "Generic tablet pack; use only as prescribed"),
    ("Azithromycin", "500 mg", "Generic tablet pack; use only as prescribed"),
    ("Aspirin", "75 mg", "Generic tablet pack; use only as advised"),
    ("Aspirin", "300 mg", "Generic tablet pack; demo listing"),
    ("Diclofenac", "50 mg", "Generic tablet pack; use only as advised"),
    ("Amlodipine", "5 mg", "Generic tablet pack; use only as prescribed"),
    ("Amlodipine", "10 mg", "Generic tablet pack; use only as prescribed"),
    ("Enalapril", "5 mg", "Generic tablet pack; use only as prescribed"),
    ("Enalapril", "10 mg", "Generic tablet pack; use only as prescribed"),
    ("Losartan", "50 mg", "Generic tablet pack; use only as prescribed"),
    ("Atorvastatin", "10 mg", "Generic tablet pack; use only as prescribed"),
    ("Atorvastatin", "20 mg", "Generic tablet pack; use only as prescribed"),
    ("Salbutamol inhaler", "100 micrograms/dose", "Generic inhaler; use as directed"),
    ("Ferrous sulfate", "200 mg", "Generic tablet pack; demo listing"),
    ("Folic acid", "5 mg", "Generic tablet pack; demo listing"),
]

BASE_PRICES = [
    "24.00", "38.00", "42.00", "48.00", "72.00", "85.00", "20.00", "34.00", "22.00", "39.00",
    "15.00", "35.00", "48.00", "30.00", "49.00", "55.00", "89.00", "18.00", "29.00", "33.00",
    "36.00", "58.00", "31.00", "45.00", "44.00", "52.00", "84.00", "210.00", "28.00", "16.00",
]


class Command(BaseCommand):
    help = "Create fictional pharmacies, demo accounts, medicines, and stock in five Ethiopian cities."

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
            for row in PHARMACIES if row.get("username")
        }

        admin, _ = User.objects.get_or_create(username="demo_admin", defaults={"email": "demo-admin@example.test"})
        admin.is_staff = True
        admin.is_superuser = True
        admin.email = "demo-admin@example.test"
        admin.set_password(admin_password)
        admin.save()

        pharmacy_records = []
        for pharmacy_index, record in enumerate(PHARMACIES):
            owner = None
            if record.get("username"):
                owner, _ = User.objects.get_or_create(
                    username=record["username"],
                    defaults={"email": f"{record['username']}@example.test"},
                )
                owner.is_staff = False
                owner.is_superuser = False
                owner.email = f"{record['username']}@example.test"
                owner.set_password(pharmacy_passwords[record["username"]])
                owner.save()

            pharmacy, _ = Pharmacy.objects.update_or_create(
                name=record["name"],
                city=record["city"],
                defaults={
                    "address": record["address"],
                    "phone": record["phone"],
                    "latitude": record["latitude"],
                    "longitude": record["longitude"],
                    "owner": owner,
                },
            )
            pharmacy_records.append(pharmacy)

            opening_hour = 8 + (pharmacy_index % 3)
            closing_hour = 19 + (pharmacy_index % 3)
            for weekday in range(7):
                is_closed = weekday == 6 and pharmacy_index % 3 == 0
                OpeningHours.objects.update_or_create(
                    pharmacy=pharmacy,
                    weekday=weekday,
                    defaults={
                        "opens_at": None if is_closed else time(opening_hour, 0),
                        "closes_at": None if is_closed else time(closing_hour, 0),
                        "is_closed": is_closed,
                    },
                )

        medicines = []
        for name, strength, description in MEDICINES:
            medicine, _ = Medicine.objects.update_or_create(
                name=name,
                strength=strength,
                defaults={"description": description},
            )
            medicines.append(medicine)

        for pharmacy_index, pharmacy in enumerate(pharmacy_records):
            for medicine_index, medicine in enumerate(medicines):
                quantity = (pharmacy_index * 7 + medicine_index * 3) % 23
                base_price = Decimal(BASE_PRICES[medicine_index])
                city_adjustment = Decimal(pharmacy_index % 5) * Decimal("1.50")
                local_adjustment = Decimal((pharmacy_index + medicine_index) % 4) * Decimal("0.75")
                Stock.objects.update_or_create(
                    pharmacy=pharmacy,
                    medicine=medicine,
                    defaults={
                        "quantity": quantity,
                        "price": base_price + city_adjustment + local_adjustment,
                    },
                )

        self.stdout.write(self.style.SUCCESS(
            "Created or updated fictional PillPoint demo data: 15 pharmacies, 30 medicines, and 450 stock listings across Bahir Dar, Addis Ababa, Gondar, Hawassa, and Mekelle."
        ))
        self.stdout.write("Admin account ready: demo_admin (password read privately).")
        for record in PHARMACIES:
            if record.get("username"):
                self.stdout.write(f"Pharmacy account ready: {record['username']} (password read privately).")
