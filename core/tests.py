from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase
from .models import Medicine, Pharmacy, Stock


class PillPointApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="pharmacy-a", password="demo-pass-123")
        self.other_owner = User.objects.create_user(username="pharmacy-b", password="demo-pass-456")
        self.admin = User.objects.create_superuser(username="admin", password="admin-pass-123", email="admin@example.test")
        self.pharmacy = Pharmacy.objects.create(name="Addis Care", city="Addis Ababa", address="Bole", phone="0911000000", owner=self.owner, latitude=9.03, longitude=38.74)
        self.other_pharmacy = Pharmacy.objects.create(name="Hope Pharmacy", city="Adama", address="Main Road", phone="0911222333", owner=self.other_owner, latitude=8.55, longitude=39.27)
        self.medicine = Medicine.objects.create(name="Paracetamol", strength="500 mg", description="Pain relief")
        self.stock = Stock.objects.create(pharmacy=self.pharmacy, medicine=self.medicine, quantity=12, price="25.50")
        self.other_stock = Stock.objects.create(pharmacy=self.other_pharmacy, medicine=self.medicine, quantity=5, price="30.00")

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

    def test_seed_demo_is_repeatable_and_creates_fictional_bahir_dar_records(self):
        call_command("seed_demo", verbosity=0)
        initial_count = Stock.objects.count()
        call_command("seed_demo", verbosity=0)
        self.assertEqual(Stock.objects.count(), initial_count)
        self.assertEqual(Pharmacy.objects.filter(city="Bahir Dar").count(), 3)
        self.assertEqual(Medicine.objects.filter(name="Paracetamol", strength="500 mg").count(), 1)
        demo_user = get_user_model().objects.get(username="demo_blue_nile")
        self.assertTrue(demo_user.check_password("BlueNileDemo26!"))

    def test_openapi_schema_and_swagger_ui_are_public(self):
        schema = self.client.get("/api/schema/")
        self.assertEqual(schema.status_code, status.HTTP_200_OK)
        self.assertIn("PillPoint API", schema.content.decode())
        docs = self.client.get("/api/docs/")
        self.assertEqual(docs.status_code, status.HTTP_200_OK)
        self.assertContains(docs, 'id="swagger-ui"')
