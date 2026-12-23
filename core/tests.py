from rest_framework import status
from rest_framework.test import APITestCase
from .models import Medicine, Pharmacy, Stock


class PillPointApiTests(APITestCase):
    def setUp(self):
        self.pharmacy = Pharmacy.objects.create(name="Addis Care", city="Addis Ababa", address="Bole", phone="0911000000")
        self.medicine = Medicine.objects.create(name="Paracetamol", strength="500 mg", description="Pain relief")
        self.stock = Stock.objects.create(pharmacy=self.pharmacy, medicine=self.medicine, quantity=12, price="25.50")

    def test_pharmacy_crud_and_missing_record(self):
        response = self.client.post("/api/pharmacies/", {"name": "Hope", "city": "Adama", "address": "Main road", "phone": "0911222333"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        pharmacy_id = response.data["id"]
        self.assertEqual(self.client.get(f"/api/pharmacies/{pharmacy_id}/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.patch(f"/api/pharmacies/{pharmacy_id}/", {"city": "Hawassa"}, format="json").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(f"/api/pharmacies/{pharmacy_id}/").status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get("/api/pharmacies/9999/").status_code, status.HTTP_404_NOT_FOUND)

    def test_medicine_crud_duplicates_and_invalid_data(self):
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
        duplicate = self.client.post("/api/stock/", {"pharmacy": self.pharmacy.id, "medicine": self.medicine.id, "quantity": 2, "price": "20"}, format="json")
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        invalid = self.client.post("/api/stock/", {"pharmacy": self.pharmacy.id, "medicine": self.medicine.id, "quantity": -2, "price": 0}, format="json")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.patch(f"/api/stock/{self.stock.id}/", {"quantity": 0}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(f"/api/stock/{self.stock.id}/").status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get("/api/stock/9999/").status_code, status.HTTP_404_NOT_FOUND)

    def test_search_requires_medicine_filters_city_and_only_in_stock_cheapest_first(self):
        pharmacy2 = Pharmacy.objects.create(name="Budget Pharmacy", city="Addis Ababa", address="Piassa", phone="0911888888")
        Stock.objects.create(pharmacy=pharmacy2, medicine=self.medicine, quantity=3, price="18.00")
        no_stock_medicine = Medicine.objects.create(name="Aspirin", strength="100 mg")
        Stock.objects.create(pharmacy=self.pharmacy, medicine=no_stock_medicine, quantity=0, price="5.00")
        self.assertEqual(self.client.get("/api/search/").status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.get("/api/search/?medicine=para&city=addis")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["price"] for row in response.data], ["18.00", "25.50"])
        self.assertEqual(self.client.get("/api/search/?medicine=para&city=adama").data, [])
