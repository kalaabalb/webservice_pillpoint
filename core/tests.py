from datetime import time, timedelta
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from threading import Barrier
from django.core.cache import cache
from django.db import close_old_connections, connection
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from .management.commands.seed_demo import MEDICINES
from .models import Medicine, OpeningHours, Pharmacy, Reservation, Stock, StockHistory


class PillPointApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.owner = User.objects.create_user(username="pharmacy-a", password="demo-pass-123")
        self.other_owner = User.objects.create_user(username="pharmacy-b", password="demo-pass-456")
        self.admin = User.objects.create_superuser(username="admin", password="admin-pass-123", email="admin@example.test")
        self.pharmacy = Pharmacy.objects.create(name="Addis Care", city="Addis Ababa", address="Bole", phone="0911000000", owner=self.owner, latitude=9.03, longitude=38.74)
        self.other_pharmacy = Pharmacy.objects.create(name="Hope Pharmacy", city="Adama", address="Main Road", phone="0911222333", owner=self.other_owner, latitude=8.55, longitude=39.27)
        self.medicine = Medicine.objects.create(name="Paracetamol", strength="500 mg", description="Pain relief")
        self.stock = Stock.objects.create(pharmacy=self.pharmacy, medicine=self.medicine, quantity=12, price="25.50")
        self.other_stock = Stock.objects.create(pharmacy=self.other_pharmacy, medicine=self.medicine, quantity=5, price="30.00")

    def test_site_root_redirects_to_same_origin_client(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        self.assertEqual(response["Location"], "/client/")

    def test_admin_pharmacy_crud_and_missing_record(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post("/api/pharmacies/", {"name": "Hope", "city": "Adama", "address": "Main road", "phone": "0911222333"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        pharmacy_id = response.data["id"]
        self.assertEqual(self.client.get(f"/api/pharmacies/{pharmacy_id}/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.patch(f"/api/pharmacies/{pharmacy_id}/", {"city": "Hawassa"}, format="json").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(f"/api/pharmacies/{pharmacy_id}/").status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get("/api/pharmacies/9999/").status_code, status.HTTP_404_NOT_FOUND)

    def test_medicine_crud_duplicates_and_invalid_data(self):
        self.client.force_authenticate(user=self.admin)
        duplicate = self.client.post("/api/medicines/", {"name": "Paracetamol", "strength": "500 mg"}, format="json")
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        invalid = self.client.post("/api/medicines/", {"name": "", "strength": ""}, format="json")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        created = self.client.post("/api/medicines/", {"name": "Ibuprofen", "strength": "200 mg"}, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        medicine_id = created.data["id"]
        self.assertEqual(self.client.put(f"/api/medicines/{medicine_id}/", {"name": "Ibuprofen", "strength": "400 mg", "description": ""}, format="json").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(f"/api/medicines/{medicine_id}/").status_code, status.HTTP_204_NO_CONTENT)

    def test_stock_crud_duplicate_and_validation(self):
        self.client.force_authenticate(user=self.owner)
        duplicate = self.client.post("/api/stock/", {"pharmacy": self.pharmacy.id, "medicine": self.medicine.id, "quantity": 2, "price": "20"}, format="json")
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        invalid = self.client.post("/api/stock/", {"medicine": self.medicine.id, "quantity": -2, "price": 0}, format="json")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.patch(f"/api/stock/{self.stock.id}/", {"quantity": 7}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        history = StockHistory.objects.filter(stock=self.stock).latest("recorded_at")
        self.assertEqual(history.action, StockHistory.Action.UPDATED)
        self.assertEqual(history.quantity_after, 7)
        self.assertEqual(history.actor, self.owner)
        self.assertEqual(self.client.delete(f"/api/stock/{self.stock.id}/").status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get("/api/stock/9999/").status_code, status.HTTP_404_NOT_FOUND)

    def test_search_is_public_filters_city_stock_and_sorts_prices(self):
        Stock.objects.create(pharmacy=self.other_pharmacy, medicine=Medicine.objects.create(name="Aspirin", strength="100 mg"), quantity=0, price="5.00")
        self.assertEqual(self.client.get("/api/search/").status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.get("/api/search/?medicine=para&city=addis")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["price"] for row in response.data], ["25.50"])
        other_city_results = self.client.get("/api/search/?medicine=para&city=adama").data
        self.assertEqual([row["price"] for row in other_city_results], ["30.00"])
        descending = self.client.get("/api/search/?medicine=para&sort=-price")
        self.assertEqual([row["price"] for row in descending.data], ["30.00", "25.50"])
        self.assertEqual(self.client.get("/api/medicines/").status_code, status.HTTP_200_OK)

    def test_anonymous_users_can_read_but_cannot_write(self):
        self.assertEqual(self.client.get("/api/stock/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.post("/api/stock/", {"medicine": self.medicine.id, "quantity": 3, "price": "12.50"}, format="json").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.post("/api/medicines/", {"name": "Cetirizine", "strength": "10 mg"}, format="json").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get("/api/my-pharmacy/").status_code, status.HTTP_401_UNAUTHORIZED)

    def test_pharmacy_owner_cannot_read_other_stock_in_dashboard_or_change_it(self):
        self.client.force_authenticate(user=self.owner)
        rows = self.client.get("/api/stock/").data
        self.assertEqual([row["id"] for row in rows], [self.stock.id])
        response = self.client.patch(f"/api/stock/{self.other_stock.id}/", {"quantity": 500}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.patch(f"/api/pharmacies/{self.other_pharmacy.id}/", {"city": "Hacked"}, format="json").status_code, status.HTTP_403_FORBIDDEN)
        created = self.client.post("/api/stock/", {"pharmacy": self.other_pharmacy.id, "medicine": Medicine.objects.create(name="Vitamin C", strength="500 mg").id, "quantity": 9, "price": "18.00"}, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["pharmacy"], self.pharmacy.id)

    def test_token_endpoint_and_my_pharmacy(self):
        token_response = self.client.post("/api/auth/token/", {"username": "pharmacy-a", "password": "demo-pass-123"}, format="json")
        self.assertEqual(token_response.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token_response.data['token']}")
        response = self.client.get("/api/my-pharmacy/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.pharmacy.id)

    def test_distance_search_orders_by_haversine_and_requires_valid_coordinates(self):
        response = self.client.get("/api/search/?medicine=para&sort=distance&latitude=8.55&longitude=39.27")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["pharmacy"], self.other_pharmacy.id)
        self.assertEqual(response.data[0]["distance_km"], 0.0)
        self.assertGreater(response.data[1]["distance_km"], 0)
        invalid = self.client.get("/api/search/?medicine=para&sort=distance&latitude=100&longitude=39")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

    def test_old_stock_is_marked_stale_and_history_is_private_to_its_pharmacy(self):
        Stock.objects.filter(pk=self.stock.pk).update(last_confirmed_at=timezone.now() - timedelta(days=8))
        response = self.client.get("/api/search/?medicine=para")
        self.assertTrue(response.data[0]["stock_is_stale"])
        self.client.force_authenticate(user=self.owner)
        private_history = self.client.get("/api/my-stock-history/")
        self.assertEqual(private_history.status_code, status.HTTP_200_OK)
        self.client.force_authenticate(user=self.other_owner)
        self.assertEqual(self.client.get("/api/my-stock-history/").data, [])

    def test_stock_csv_import_updates_valid_rows_and_reports_each_bad_row(self):
        self.client.force_authenticate(user=self.owner)
        upload = SimpleUploadedFile(
            "stock.csv",
            b"medicine_name,strength,quantity,price\nParacetamol,500 mg,33,22.00\nUnknown Drug,10 mg,3,1.00\nIbuprofen,400 mg,-1,20.00\n",
            content_type="text/csv",
        )
        response = self.client.post("/api/stock/import/", {"file": upload}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["created"], 0)
        self.assertEqual(response.data["updated"], 1)
        self.assertEqual([error["line"] for error in response.data["errors"]], [3, 4])
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 33)
        self.assertEqual(StockHistory.objects.filter(stock=self.stock, action=StockHistory.Action.IMPORTED).count(), 1)

    def test_search_autocomplete_fuzzy_typo_price_and_open_now_filters(self):
        suggestions = self.client.get("/api/search/suggestions/?q=para")
        self.assertEqual(suggestions.status_code, status.HTTP_200_OK)
        self.assertEqual(suggestions.data[0]["name"], "Paracetamol")
        typo_suggestions = self.client.get("/api/search/suggestions/?q=paracetmol")
        self.assertEqual(typo_suggestions.status_code, status.HTTP_200_OK)
        self.assertTrue(any(row["name"] == "Paracetamol" for row in typo_suggestions.data))
        typo_search = self.client.get("/api/search/?medicine=paracetmol")
        self.assertEqual(typo_search.status_code, status.HTTP_200_OK)
        self.assertEqual(len(typo_search.data), 2)

        filtered = self.client.get("/api/search/?medicine=para&min_price=26&max_price=31")
        self.assertEqual([row["price"] for row in filtered.data], ["30.00"])
        invalid_filter = self.client.get("/api/search/?medicine=para&min_price=40&max_price=20")
        self.assertEqual(invalid_filter.status_code, status.HTTP_400_BAD_REQUEST)

        today = timezone.localtime().weekday()
        OpeningHours.objects.create(pharmacy=self.pharmacy, weekday=today, opens_at=time(0, 0), closes_at=time(23, 59, 59))
        OpeningHours.objects.create(pharmacy=self.other_pharmacy, weekday=today, is_closed=True)
        open_now = self.client.get("/api/search/?medicine=para&open_now=true")
        self.assertEqual(open_now.status_code, status.HTTP_200_OK)
        self.assertEqual([row["pharmacy"] for row in open_now.data], [self.pharmacy.id])
        self.assertTrue(open_now.data[0]["pharmacy_open_now"])
        self.assertEqual(open_now.data[0]["pharmacy_hours_today"], "00:00–23:59")

    def test_seed_demo_is_repeatable_and_creates_fictional_data_across_five_cities(self):
        demo_passwords = {
            "PILLPOINT_ADMIN_PASSWORD": "classroom-admin-test-only",
            "PILLPOINT_BLUE_NILE_PASSWORD": "classroom-blue-nile-test-only",
            "PILLPOINT_LAKEVIEW_PASSWORD": "classroom-lakeview-test-only",
            "PILLPOINT_TANA_PASSWORD": "classroom-tana-test-only",
        }
        with patch.dict("os.environ", demo_passwords):
            call_command("seed_demo", verbosity=0)
            seeded_names = [
                "Blue Nile Community Pharmacy", "Lakeview Family Pharmacy", "Tana Wellness Pharmacy",
                "Bole Corner Pharmacy", "Entoto Family Pharmacy", "Green Addis Pharmacy",
                "Gondar Castle Pharmacy", "Simien Care Pharmacy", "Royal Enclosure Pharmacy",
                "Hawassa Lake Pharmacy", "Sidama Wellness Pharmacy", "Rift Valley Family Pharmacy",
                "Mekelle Cross Pharmacy", "Tigray Family Pharmacy", "Mekelle Central Pharmacy",
            ]
            seeded_medicine_names = {name for name, _, _ in MEDICINES}
            initial_counts = (
                Pharmacy.objects.filter(name__in=seeded_names).count(),
                Medicine.objects.filter(name__in=seeded_medicine_names).count(),
                Stock.objects.filter(pharmacy__name__in=seeded_names).count(),
                OpeningHours.objects.filter(pharmacy__name__in=seeded_names).count(),
            )
            call_command("seed_demo", verbosity=0)
        self.assertEqual(initial_counts, (15, 30, 450, 105))
        self.assertEqual(
            (
                Pharmacy.objects.filter(name__in=seeded_names).count(),
                Medicine.objects.filter(name__in=seeded_medicine_names).count(),
                Stock.objects.filter(pharmacy__name__in=seeded_names).count(),
                OpeningHours.objects.filter(pharmacy__name__in=seeded_names).count(),
            ),
            initial_counts,
        )
        self.assertEqual(
            set(Pharmacy.objects.filter(name__in=seeded_names).values_list("city", flat=True)),
            {"Bahir Dar", "Addis Ababa", "Gondar", "Hawassa", "Mekelle"},
        )
        self.assertEqual(Pharmacy.objects.filter(city="Bahir Dar", name__in=seeded_names).count(), 3)
        self.assertFalse(Pharmacy.objects.filter(name__in=seeded_names, latitude__isnull=True).exists())
        self.assertGreater(Stock.objects.filter(pharmacy__name__in=seeded_names, quantity=0).count(), 0)
        self.assertGreater(Stock.objects.filter(pharmacy__name__in=seeded_names).values("price").distinct().count(), 30)
        self.assertEqual(OpeningHours.objects.filter(pharmacy__name__in=seeded_names, is_closed=True).count(), 5)
        self.assertEqual(Medicine.objects.filter(name="Paracetamol", strength="500 mg").count(), 1)
        demo_user = get_user_model().objects.get(username="demo_blue_nile")
        self.assertTrue(demo_user.check_password(demo_passwords["PILLPOINT_BLUE_NILE_PASSWORD"]))

    def test_openapi_schema_and_swagger_ui_are_public(self):
        schema = self.client.get("/api/schema/")
        self.assertEqual(schema.status_code, status.HTTP_200_OK)
        self.assertIn("PillPoint API", schema.content.decode())
        docs = self.client.get("/api/docs/")
        self.assertEqual(docs.status_code, status.HTTP_200_OK)
        self.assertContains(docs, 'id="swagger-ui"')

    def create_reservation(self, stock=None, quantity=2, phone="+251900000001"):
        stock = stock or self.stock
        return self.client.post("/api/reservations/", {
            "stock": stock.id,
            "quantity": quantity,
            "patient_name": "Demo Patient",
            "patient_phone": phone,
        }, format="json")

    def test_patient_reservation_returns_private_pickup_details_without_contact_fields(self):
        response = self.create_reservation(quantity=4)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["quantity"], 4)
        self.assertNotIn("patient_name", response.data)
        self.assertNotIn("patient_phone", response.data)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 8)
        lookup = self.client.get(f"/api/reservations/{response.data['pickup_code']}/")
        self.assertEqual(lookup.status_code, status.HTTP_200_OK)
        self.assertNotIn("patient_name", lookup.data)
        self.assertEqual(lookup.data["pharmacy_name"], self.pharmacy.name)

    def test_reservation_cannot_oversell_and_stock_with_reservations_cannot_be_deleted(self):
        response = self.create_reservation(quantity=8)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        response = self.create_reservation(quantity=5, phone="+251900000002")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 4)
        response = self.create_reservation(quantity=2)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.client.force_authenticate(user=self.owner)
        delete_response = self.client.delete(f"/api/stock/{self.stock.id}/")
        self.assertEqual(delete_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_repeated_reservations_by_one_phone_have_an_active_quantity_limit(self):
        first = self.create_reservation(quantity=8)
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self.create_reservation(quantity=3)
        self.assertEqual(second.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("at most 10 packs", second.data["detail"])
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 4)

    def test_reservation_throttle_blocks_phone_rotation_from_one_ip(self):
        cache.clear()
        responses = [
            self.create_reservation(quantity=1, phone=f"09000000{index:02}")
            for index in range(11)
        ]
        self.assertEqual([response.status_code for response in responses], [201] * 10 + [429])
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 2)
        cache.clear()

    def test_pharmacy_and_medicine_delete_with_reservations_return_clear_400(self):
        created = self.create_reservation(quantity=1)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.client.force_authenticate(user=self.admin)
        pharmacy_delete = self.client.delete(f"/api/pharmacies/{self.pharmacy.id}/")
        medicine_delete = self.client.delete(f"/api/medicines/{self.medicine.id}/")
        stock_delete = self.client.delete(f"/api/stock/{self.stock.id}/")
        for response in (pharmacy_delete, medicine_delete, stock_delete):
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("reservation", response.data["detail"].lower())
        self.assertTrue(Pharmacy.objects.filter(pk=self.pharmacy.pk).exists())
        self.assertTrue(Medicine.objects.filter(pk=self.medicine.pk).exists())
        self.assertTrue(Stock.objects.filter(pk=self.stock.pk).exists())

    def test_only_owner_sees_patient_details_and_can_update_reservation_status(self):
        created = self.create_reservation(quantity=3)
        reservation_id = Reservation.objects.get(pickup_code=created.data["pickup_code"]).id
        self.client.force_authenticate(user=self.other_owner)
        self.assertEqual(self.client.get("/api/my-reservations/").data, [])
        foreign = self.client.patch(f"/api/my-reservations/{reservation_id}/", {"status": "confirmed"}, format="json")
        self.assertEqual(foreign.status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(user=self.owner)
        private_list = self.client.get("/api/my-reservations/")
        self.assertEqual(private_list.data[0]["patient_name"], "Demo Patient")
        confirmed = self.client.patch(f"/api/my-reservations/{reservation_id}/", {"status": "confirmed"}, format="json")
        self.assertEqual(confirmed.status_code, status.HTTP_200_OK)
        self.assertEqual(confirmed.data["status"], "confirmed")
        invalid_transition = self.client.patch(f"/api/my-reservations/{reservation_id}/", {"status": "rejected"}, format="json")
        self.assertEqual(invalid_transition.status_code, status.HTTP_400_BAD_REQUEST)
        completed = self.client.patch(f"/api/my-reservations/{reservation_id}/", {"status": "completed"}, format="json")
        self.assertEqual(completed.status_code, status.HTTP_200_OK)
        self.assertEqual(completed.data["status"], "completed")

    def test_reject_and_expire_release_reserved_stock_once(self):
        rejected = self.create_reservation(quantity=3)
        reservation_id = Reservation.objects.get(pickup_code=rejected.data["pickup_code"]).id
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(f"/api/my-reservations/{reservation_id}/", {"status": "rejected"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 12)

        expired = self.create_reservation(quantity=4)
        reservation = Reservation.objects.get(pickup_code=expired.data["pickup_code"])
        Reservation.objects.filter(pk=reservation.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        public_status = self.client.get(f"/api/reservations/{reservation.pickup_code}/")
        self.assertEqual(public_status.data["status"], "expired")
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 12)
        self.assertTrue(StockHistory.objects.filter(stock=self.stock, action=StockHistory.Action.RELEASED).exists())
        self.client.get("/api/reservations/")
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 12)

        confirmed_response = self.create_reservation(quantity=2)
        confirmed = Reservation.objects.get(pickup_code=confirmed_response.data["pickup_code"])
        self.client.force_authenticate(user=self.owner)
        confirmation = self.client.patch(f"/api/my-reservations/{confirmed.id}/", {"status": "confirmed"}, format="json")
        self.assertEqual(confirmation.status_code, status.HTTP_200_OK)
        Reservation.objects.filter(pk=confirmed.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
        expired_response = self.client.get(f"/api/reservations/{confirmed.pickup_code}/")
        self.assertEqual(expired_response.data["status"], "expired")
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 12)

class SQLiteConcurrentReservationTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        cache.clear()
        self.pharmacy = Pharmacy.objects.create(name="Race Test Pharmacy", city="Adama", address="Test Road", phone="0900000000")
        self.medicine = Medicine.objects.create(name="Race Test Medicine", strength="1 pack")
        self.stock = Stock.objects.create(pharmacy=self.pharmacy, medicine=self.medicine, quantity=5, price="10.00")

    def test_simultaneous_reservations_cannot_oversell_sqlite(self):
        self.assertEqual(connection.vendor, "sqlite")
        barrier = Barrier(2)

        def reserve(patient_name):
            close_old_connections()
            client = APIClient()
            barrier.wait(timeout=5)
            response = client.post("/api/v1/reservations/", {
                "stock": self.stock.pk,
                "quantity": 4,
                "patient_name": patient_name,
                "patient_phone": f"09000000{len(patient_name):02d}",
            }, format="json")
            close_old_connections()
            return response.status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(reserve, ["Patient One", "Patient Two"]))
        self.stock.refresh_from_db()
        self.assertCountEqual(statuses, [status.HTTP_201_CREATED, status.HTTP_409_CONFLICT])
        self.assertEqual(self.stock.quantity, 1)
        self.assertEqual(Reservation.objects.filter(stock=self.stock).count(), 1)


class ProductionSettingsTests(SimpleTestCase):
    def test_debug_off_requires_an_explicit_signing_secret(self):
        import os
        import subprocess
        import sys
        from pathlib import Path

        project_dir = Path(__file__).resolve().parent.parent
        environment = os.environ.copy()
        environment["DJANGO_DEBUG"] = "false"
        environment.pop("DJANGO_SECRET_KEY", None)
        result = subprocess.run(
            [sys.executable, "manage.py", "check"],
            cwd=project_dir,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Set DJANGO_SECRET_KEY", result.stderr)

    def test_secret_and_debug_can_be_set_for_non_debug_mode(self):
        import os
        import subprocess
        import sys
        from pathlib import Path

        project_dir = Path(__file__).resolve().parent.parent
        environment = os.environ.copy()
        environment["DJANGO_DEBUG"] = "false"
        environment["DJANGO_SECRET_KEY"] = "test-only-settings-secret"
        result = subprocess.run(
            [sys.executable, "manage.py", "shell", "-c", "from django.conf import settings; print(settings.DEBUG)"],
            cwd=project_dir,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.rstrip().endswith("False"))
