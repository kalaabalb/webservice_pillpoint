# Testing and Postman guide

## Automated checks actually run

For a fresh clone, export the local settings required by the secure defaults first (example: `export DJANGO_SECRET_KEY=local-only-replace-me` and `export DJANGO_DEBUG=true`), then run the listed Django commands.

- `.venv/bin/python manage.py check` — passed.
- `.venv/bin/python manage.py test core` — 20 passed (including SQLite race, repeated phone-limit and protected-delete regressions).
- `.venv/bin/python manage.py spectacular --validate --file /tmp/pillpoint-v1.yaml` — passed without schema validation errors.
- `node --check` on `client/assets/i18n.js`, `search.js`, `dashboard.js`, and `login.js` — passed.
- `node --test client/tests/language.test.cjs` — 2 passed; checks all HTML/script translation keys exist in English and Amharic.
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

Captured screenshots: public landing desktop/mobile, login desktop, populated Bahir Dar search results with map tiles, generated pickup code, pharmacy dashboard, and CSV row-level error feedback. They are in `docs/screenshots/` and embedded in the report draft. Pickup queue and Swagger screenshots were not captured.

## Reservation safety regressions

The core suite now includes a `TransactionTestCase` that issues two reservation POSTs concurrently through separate connections against SQLite. With five units available and two four-unit requests, it requires exactly one `201`, one `409`, one saved reservation, and one unit left. This test passed five consecutive isolated runs and passed in the full suite. The view retries transient SQLite `database is locked`/`table is locked` errors around expiry processing, serializer lookup and the stock update transaction; this converts the observed shared-cache lock error into a retry, then the conditional stock update decides the winner.

A repeated-request test reserves eight active packs for the same submitted phone and verifies a further three-pack request returns `429` without changing stock. A deletion test creates a reservation, then tries deleting its stock, pharmacy and medicine; each returns `400` with a reservation-related explanation, and the records remain.

The phone cap is a simple identifier-based guard. The app does not verify phone ownership, so it is not identity proof.

## Captured demo screenshots

The four requested screenshots are included in `docs/screenshots/` and embedded in `docs/report-draft.md`: search results with loaded map tiles, a generated pickup code, the seeded pharmacy dashboard and the real dashboard CSV row-error response.


## Phase 2 regression checks

- The reservation endpoint's scoped DRF throttle defaults to 10 POSTs/hour per source IP. Its test rotates phone values, accepts ten one-pack requests, then returns 429 for request eleven without overselling. This is an in-process throttle and does not verify identity or coordinate across multiple server processes.
- Settings tests verify `DEBUG=False` refuses to start without `DJANGO_SECRET_KEY`, and that a supplied key starts in non-debug mode. The local README commands explicitly set a development-only key and `DJANGO_DEBUG=true`.
- The translation test checks every `data-i18n`, placeholder and aria label and each dynamic `t()` key in both language dictionaries. Browser checks at 390px verified Amharic placeholder, result/empty text and dashboard stock text with no horizontal overflow. The text still needs Amharic proofreading.
