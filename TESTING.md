# Postman checks and report screenshots

Start Django with `python manage.py runserver`, then set Postman's base URL to `http://127.0.0.1:8000`. Use **Body → raw → JSON** for POST, PUT, and PATCH requests.

For consistent examples, run `python manage.py seed_demo` first. The fictional local accounts are listed in the README.

## Suggested Postman requests

1. **Create pharmacy** — `POST /api/pharmacies/` with `{"name":"PillPoint Pharmacy","city":"Addis Ababa","address":"Bole Road","phone":"0911000000"}`. Expect **201**.
2. **List/read/update/delete pharmacy** — `GET /api/pharmacies/`, `GET /api/pharmacies/1/`, `PATCH /api/pharmacies/1/` with `{"city":"Adama"}`, then `DELETE /api/pharmacies/1/`. Expect **200**, **200**, **200**, and **204**. Use an ID returned by your create request.
3. **Create medicine** — `POST /api/medicines/` with `{"name":"Paracetamol","strength":"500 mg","description":"Pain relief"}`. Expect **201**.
4. **Duplicate medicine validation** — submit the same name and strength again. Expect **400**.
5. **Create stock** — `POST /api/stock/` with pharmacy and medicine IDs returned above and `{"pharmacy":1,"medicine":1,"quantity":20,"price":"35.00"}`. Expect **201**.
6. **Invalid stock validation** — post quantity `-1` or price `0`. Expect **400**.
7. **Medicine search** — `GET /api/search/?medicine=para&city=Addis%20Ababa`. Expect **200** with matching available stock in ascending price order.
8. **Missing search term** — `GET /api/search/`. Expect **400**.
9. **Missing record** — `GET /api/medicines/999999/`. Expect **404**.
10. **Distance search** — `GET /api/search/?medicine=para&sort=distance&latitude=11.600&longitude=37.374`. Expect **200**, closest matching stock first, with `distance_km` values.
11. **Token login** — `POST /api/auth/token/` with `{"username":"demo_blue_nile","password":"BlueNileDemo26!"}`. Expect **200** and a token. Use `Authorization: Token <token>` for pharmacy stock writes.
12. **API docs** — open `GET /api/docs/` for Swagger UI and `GET /api/schema/` for the OpenAPI schema.
13. **Patient reserve** — `POST /api/reservations/` with `{"stock":1,"quantity":2,"patient_name":"Demo Patient","patient_phone":"+251900000001"}`. Expect **201** with a pickup code and expiry, no patient fields, and the public stock quantity reduced by 2.
14. **Pharmacy reservation queue** — sign in with a pharmacy account, call `GET /api/my-reservations/`, then `PATCH /api/my-reservations/{id}/` with `{"status":"confirmed"}` and later `{"status":"completed"}`. Expect **200** and private contact fields only on the owning pharmacy response.
15. **Reject/refund quantity** — create a reservation and PATCH it to `{"status":"rejected"}`. Expect **200** and the reserved quantity returned to stock.
16. **Oversell protection** — reserve the available amount, then request one extra unit. Expect **409** and no negative stock.
17. **Medicine suggestions** — `GET /api/search/suggestions/?q=paracetmol`. Expect **200** with a close `Paracetamol` suggestion.
18. **Search filters** — try `GET /api/search/?medicine=para&city=Bahir%20Dar&min_price=20&max_price=25&open_now=true`. Expect only matching in-stock records in the selected price band whose pharmacy hours include the current local time.
19. **Stock freshness and history** — update an owned stock row and inspect `GET /api/my-stock-history/`. Expect an `updated` history entry, the new quantity, and a refreshed `last_confirmed_at`. Set that timestamp to more than seven days old in Django admin or a local shell; public results should set `stock_is_stale` to `true`.
20. **CSV import** — sign in as a pharmacy and upload a UTF-8 CSV with `medicine_name,strength,quantity,price`. Include one existing medicine row and one unknown medicine row. Expect valid rows to save, errors to identify source line numbers, and the dashboard chart and inventory to refresh.

Adjust the IDs in request bodies and paths to match the records created in your database. For the complete CRUD path, also exercise PUT/PATCH and DELETE on medicine and stock.

## Screenshots for the report

- Successful pharmacy, medicine, and stock creation responses showing **201** and JSON.
- List responses showing the created records and stock's related pharmacy/medicine fields.
- Search response showing results ordered by price and a city filter.
- Missing medicine search parameter response showing **400**.
- Duplicate medicine and invalid stock responses showing validation details and **400**.
- Missing detail record response showing **404**.
- Delete response showing **204**.
- Browser view of `client/index.html` with search results and the three management sections.
- Swagger UI showing the generated endpoint list.
- Pharmacy dashboard showing inventory totals and the low-stock warning.
