# PillPoint

**PillPoint: A RESTful Web Service for Locating Available Medicines in Ethiopian Pharmacies** is a University Web Services assignment by Abrham Chernet, Bilal Worku, Solomon Temesgen, Kalaab Alebachew, Nathan Tibebu, and Mahider Samuel.

The project uses Django, Django REST Framework, SQLite, django-cors-headers, and a plain HTML/CSS/JavaScript client. The code is kept direct and suitable for explaining in a class presentation.

## Local demo data and accounts

Complete the environment setup for your operating system first (the management commands need a secret when debug mode is off). Then run `python manage.py seed_demo`. The command prompts privately for four passwords. You can instead set `PILLPOINT_ADMIN_PASSWORD`, `PILLPOINT_BLUE_NILE_PASSWORD`, `PILLPOINT_LAKEVIEW_PASSWORD`, and `PILLPOINT_TANA_PASSWORD` in the environment before running it. These passwords are not stored in the project files. The usernames are `demo_admin`, `demo_blue_nile`, `demo_lakeview`, and `demo_tana`.

This command creates **fictional** demo data for 15 pharmacies across Bahir Dar, Addis Ababa, Gondar, Hawassa and Mekelle, 30 generic medicine listings, and 450 sample stock rows. It includes approximate map coordinates and varied opening hours, prices and availability. The sample addresses and phone numbers are invented. Only the three Bahir Dar pharmacy records have dashboard accounts. This is for class demonstrations; do not treat the data as live pharmacy availability.

Open `/admin/` for the admin site, or open `client/login.html` for the pharmacy portal. The pharmacy login can update only its own stock.

## Screenshots

Current browser captures from the redesigned client:

- Search results: [desktop](docs/ui-redesign/after/search-results-desktop.png) · [mobile, 390px](docs/ui-redesign/after/search-results-mobile-390.png)
- Reservation dialog: [closed pharmacy warning](docs/ui-redesign/after/reservation-closed-warning-desktop.png)
- Pickup code: [desktop](docs/ui-redesign/after/pickup-code-desktop.png)
- Pharmacy login: [desktop](docs/ui-redesign/after/login-desktop.png)
- Pharmacy dashboard: [desktop](docs/ui-redesign/after/dashboard-desktop.png)
- Amharic: [public search, mobile](docs/ui-redesign/after/public-amharic-mobile-390.png) · [dashboard, mobile](docs/ui-redesign/after/dashboard-amharic-mobile-390.png)

## Windows setup

Open Command Prompt in the project folder (the folder containing `manage.py`):

```bat
py -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
set DJANGO_SECRET_KEY=local-only-replace-me
set DJANGO_DEBUG=true
python manage.py makemigrations core
python manage.py migrate
python manage.py seed_demo
python manage.py test core
python manage.py runserver
```

Leave the backend running. Open a second Command Prompt in the project folder and serve the client:

```bat
cd client
py -m http.server 5500
```

Visit `http://127.0.0.1:5500/` for public search or `/login.html` for a pharmacy account. The client calls `http://127.0.0.1:8000/api/v1`. The old `/api/` routes are kept as compatibility aliases.

## API endpoints

The versioned API base is `/api/v1`. Swagger UI is at `/api/v1/docs/`; the schema is at `/api/v1/schema/`. Older `/api/` aliases are retained. Lists currently return complete arrays: pagination is planned but is not implemented. Errors use the framework responses and do not yet share one project-wide envelope.

All endpoints accept and return JSON. Django REST Framework also provides a browsable API.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET, POST | `/api/v1/pharmacies/` | List pharmacies or create one |
| GET, PUT, PATCH, DELETE | `/api/v1/pharmacies/{id}/` | Read, replace, update, or delete a pharmacy |
| GET, POST | `/api/v1/medicines/` | List medicines or create one |
| GET, PUT, PATCH, DELETE | `/api/v1/medicines/{id}/` | Read, replace, update, or delete a medicine |
| GET, POST | `/api/v1/stock/` | List stock or create a stock record |
| GET, PUT, PATCH, DELETE | `/api/v1/stock/{id}/` | Read, replace, update, or delete a stock record |
| GET | `/api/v1/search/?medicine=paracetamol&city=Addis%20Ababa` | Find available matching stock, cheapest first; city is optional |
| GET | `/api/v1/search/suggestions/?q=para` | Autocomplete medicine names and nearby spellings |
| POST | `/api/v1/auth/token/` | Exchange a pharmacy username/password for an authentication token |
| GET | `/api/v1/my-pharmacy/` | Read the signed-in pharmacy profile |
| POST | `/api/v1/reservations/` | Reserve an available quantity and receive a pickup code |
| GET | `/api/v1/reservations/{pickup_code}/` | Check pickup request status without exposing patient details |
| GET | `/api/v1/my-reservations/` | List reservations for the signed-in pharmacy, including patient details |
| PATCH | `/api/v1/my-reservations/{id}/` | Confirm, reject, or complete an owned reservation |
| GET | `/api/v1/my-stock-history/` | Read the pharmacy's last 100 stock change events |
| POST | `/api/v1/stock/import/` | Import a UTF-8 CSV into the signed-in pharmacy's own stock |
| GET | `/api/v1/schema/` | OpenAPI schema in JSON or YAML |
| GET | `/api/v1/docs/` | Swagger UI |
| GET | `/api/v1/redoc/` | ReDoc API reference |

The search requires a non-empty `medicine` parameter (HTTP 400 otherwise) and only returns stock with quantity above zero. It supports `city`, `min_price`, `max_price`, and `open_now=true`; near-matches such as a small spelling mistake use the closest medicine name. Distance sorting uses `sort=distance&latitude=...&longitude=...`. Pharmacy opening hours are managed in Django admin. Public users can read and search; authenticated pharmacy accounts can manage their own stock. Staff users manage pharmacies, medicines, and opening hours.

A phone number can have at most 10 active packs reserved across the service at once (configurable with `MAX_ACTIVE_RESERVATION_QUANTITY_PER_PHONE`). The request serializer accepts 1–25 packs, while the active-pack cap means a request above the remaining phone allowance is rejected with HTTP 429. This is a simple phone-based limit, not verified identity. The quantity is deducted in the same database transaction that creates the reservation, so later requests cannot reserve the same units. Pickup requests expire after two hours by default; the next search or reservation request marks expired pending/confirmed requests as expired and returns the reserved quantity to stock. Pharmacy status changes are `pending → confirmed → completed` or `pending → rejected`. Reservation history protects its stock record from deletion; set the quantity to zero instead. Only the owning pharmacy account (or a staff admin) can see patient name and phone.

Each stock record has a separate last-confirmed timestamp. Reservations and reservation releases appear in stock history but do not make an old pharmacy confirmation look fresh. Search cards and the pharmacy dashboard warn when stock was last confirmed more than seven days ago. The pharmacy history view includes up to 100 recent changes and is private to that pharmacy.

Reservation POSTs are also limited by source IP to 10 per hour by default (`API_RESERVATION_RATE`), in addition to the active-pack cap per submitted phone. This uses DRF's in-process throttle cache and is an abuse speed bump, not identity verification or a distributed production limiter.

The stock import accepts a multipart `file` upload (maximum 1 MB, 500 rows) with columns `medicine_name,strength,quantity,price`. Names and strengths must already exist in the medicine catalog. Valid rows are saved independently; the response reports created/updated counts and row-numbered errors, so one bad row does not discard other valid rows. Importing refreshes the stock confirmation time and writes a history entry.

Example stock JSON input:

```json
{"pharmacy": 1, "medicine": 1, "quantity": 20, "price": "35.00"}
```

## Database design

- **Pharmacy** stores name, city, address, phone, optional coordinates and an optional one-to-one owner link.
- **Medicine** stores name, strength and an optional description. The name-strength pair is unique.
- **Stock** links one pharmacy and medicine, with a unique pair, non-negative quantity, positive price, update time and last-confirmed time. Parent deletion cascades to stock unless a reservation protects that stock.
- **OpeningHours** stores one row per pharmacy and weekday, with a closed flag or opening/closing times.
- **Reservation** protects its stock row from deletion and stores pickup code, patient contact, quantity, status and expiry.
- **StockHistory** keeps action and value snapshots. Its links to stock, pharmacy, medicine and actor may become null on deletion; the saved text snapshots remain.

See `docs/diagrams/database.md` for the full fields and deletion rules.

The SQLite database is `db.sqlite3`, created locally by migrations and excluded from Git.

For a same-domain PythonAnywhere demo, see [docs/DEPLOY.md](docs/DEPLOY.md).

## Environment, Docker and CI

Django defaults to `DEBUG=False` and refuses to start without `DJANGO_SECRET_KEY`. For local README commands, the Windows/Linux steps explicitly set a local-only key and `DJANGO_DEBUG=true`. For a non-debug run, provide a unique secret and keep `DJANGO_DEBUG=false`. Django does not automatically read `.env`; export variables in your shell. For Docker, pass a prepared environment file with `docker run --env-file .env ...`. The image starts the development server for classroom use; use a production server and HTTPS before public deployment. GitHub Actions is configured to run Django checks/tests and the Node translation-key test with an explicit test key; the remote workflow was not run in this review.

Architecture, database and use-case diagrams, demo script and report draft are in `docs/`. `EXPLAIN.md` has simple explanations and likely oral questions.


## Linux setup

From the project directory (the one containing `manage.py`):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export DJANGO_SECRET_KEY=local-only-replace-me
export DJANGO_DEBUG=true
python manage.py migrate
python manage.py seed_demo
python manage.py test core
python manage.py runserver
```

In a second terminal, serve the client:

```bash
cd client
python3 -m http.server 5500
```

Open `http://127.0.0.1:5500/`. The pharmacy portal is `/login.html`.
