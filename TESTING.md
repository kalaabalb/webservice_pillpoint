# Testing and Postman guide

## Automated checks actually run

- `.venv/bin/python manage.py check` — passed.
- `.venv/bin/python manage.py test core` — 17 passed.
- `.venv/bin/python manage.py spectacular --validate --file /tmp/pillpoint-v1.yaml` — passed without schema validation errors.
- `node --check` on `client/assets/i18n.js`, `search.js`, `dashboard.js`, and `login.js` — passed.
- `git diff --check` — passed.

The Docker image and GitHub Actions workflow were added but not run locally. This is not a claim that the CI workflow has run remotely.

## Postman collection

Import `postman/PillPoint.postman_collection.json`. Set `baseUrl` to `http://127.0.0.1:8000/api/v1`. Start with public search and suggestions. Use the demo pharmacy login request; copy the response `token` into the collection `token` variable. Then run My pharmacy reservations. Create a reservation with a stock ID returned by search, then copy its pickup code to the `pickupCode` variable before lookup.

Demo credentials are in the root README. Only use fictional demo data.

## Requests to demonstrate manually

1. `GET /api/v1/search/?medicine=paracetamol&city=Bahir%20Dar&sort=price`
2. `GET /api/v1/search/?medicine=paracetmol` (typo fallback)
3. `GET /api/v1/search/?medicine=para&min_price=10&max_price=50&open_now=true`
4. `GET /api/v1/search/suggestions/?q=para`
5. `POST /api/v1/auth/token/` with demo pharmacy credentials.
6. `GET /api/v1/my-pharmacy/` with `Authorization: Token <token>`.
7. `POST /api/v1/reservations/` with stock ID, quantity, fictional patient name and phone.
8. `GET /api/v1/reservations/<pickup-code>/` to verify public-safe status.
9. `GET /api/v1/my-reservations/` with the owning pharmacy token; use PATCH on `/my-reservations/<id>/` to confirm or reject, then complete a confirmed request.
10. `POST /api/v1/stock/import/` as multipart form data using a CSV with required headers `medicine_name,strength,quantity,price`.
11. Try to update another pharmacy's stock with the wrong token and record the 403 result.
12. Open `/api/v1/docs/` and inspect the generated endpoint list.

## Screenshots for report

Capture real screenshots after starting the services: (1) desktop public search, (2) desktop results with map and filters, (3) mobile public search, (4) reservation pickup code, (5) pharmacy dashboard and low-stock/old-confirmation cards, (6) pickup queue with fictional contact details, (7) CSV row-level error feedback and history, and (8) Swagger UI. Use the instructions in `docs/screenshots/README.md`; no screenshots are currently supplied.
