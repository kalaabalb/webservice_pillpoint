# PillPoint: A RESTful Web Service for Locating Available Medicines in Ethiopian Pharmacies

**University Web Services assignment — report draft**  
**Group:** Abrham Chernet, Bilal Worku, Solomon Temesgen, Kalaab Alebachew, Nathan Tibebu, Mahider Samuel

## 1. Title page

**Project title:** PillPoint: A RESTful Web Service for Locating Available Medicines in Ethiopian Pharmacies

**Course:** University Web Services

**Group members:** Abrham Chernet, Bilal Worku, Solomon Temesgen, Kalaab Alebachew, Nathan Tibebu, Mahider Samuel

## 2. Introduction and problem statement

A person may need to contact or visit several pharmacies to learn whether a medicine is listed as available and compare its price. PillPoint demonstrates how pharmacy-entered availability can be searched through a REST API and a browser client. Stock information can become old, so the service exposes confirmation times and stale-data warnings. It does not establish that a medicine is clinically appropriate or guarantee physical stock.

## 3. Objectives

The project models pharmacies, medicines and stock; exposes REST endpoints; protects pharmacy operations; offers public medicine search and map results; and demonstrates pickup reservations and stock workflows. Its academic objective is to show HTTP operations, JSON, validation, persistence and client-server communication in a small explainable application.

## 4. Description and justification of selected technology

The project selected REST (the assignment's technology choice B). Django REST Framework provides JSON endpoints, serializers, permissions and token authentication. Django and SQLite keep the data model and local setup approachable for students. The client uses plain HTML, CSS and JavaScript. Leaflet displays map markers and OpenStreetMap supplies tiles; drf-spectacular generates Swagger UI. These choices demonstrate a common HTTP API while keeping the implementation within the assignment's Web Services scope.

## 5. System architecture or overall design

The browser client sends HTTP requests to Django REST Framework. The API validates input, checks permissions and reads or writes SQLite records. Public search and reservation lookup are available without login. Staff use a token for pharmacy and medicine catalog changes; pharmacy accounts use a token for their own stock and reservation workflows. The architecture diagram is in `diagrams/architecture.md`.

## 6. Description of implemented service operations or API endpoints

The versioned API is under `/api/v1/`; legacy `/api/` aliases remain. Public operations include `GET /search/`, `GET /search/suggestions/`, `GET /pharmacies/`, `GET /medicines/`, `POST /reservations/` and `GET /reservations/{pickup_code}/`. Staff-only catalog CRUD is provided at `/pharmacies/` and `/medicines/`. Stock CRUD is at `/stock/`; pharmacy operations include token login, `/my-pharmacy/`, `/my-reservations/`, `/my-stock-history/` and `/stock/import/`. Swagger UI is at `/api/v1/docs/`. The Postman collection executes status demonstrations for both catalog resources; observed results are in Section 9 and `TESTING.md`.

## 7. Database design

The main entities are Pharmacy, Medicine, Stock, OpeningHours, Reservation and StockHistory. Stock has a unique pharmacy/medicine pair and stores quantity, price and confirmation timestamps. Reservation references stock and stores pickup code, quantity, patient contact details, status and expiry. Stock history preserves change details and can retain a deleted stock association as null. See `diagrams/database.md` for the entity relationship diagram.

## 8. Implementation details

The public client supports search, city and price filters, opening hours, typo suggestions, map and distance sorting, and pickup requests. The pharmacy dashboard shows stock, low-stock and old-confirmation warnings, history, pickup requests, a quantity chart and CSV import feedback. English and Amharic are supported; Amharic text is marked for proofreading. Reservation quantity changes occur in a database transaction, transient SQLite lock errors are retried, and an active-pack cap is enforced per submitted phone number. Expiry processing runs during relevant requests. These are class-project mechanisms, not verified identity or production operations.

## 9. Testing procedures and results

On 2026-12-24, the Postman collection was run with Newman against the local service using the seeded `demo_admin` staff token. All 24 requests and all 27 assertions passed. For both pharmacies and medicines, create returned 201; list, get-by-ID and update returned 200; delete returned 204; invalid input returned 400; and a missing ID returned 404. The collection also ran public search, suggestions, reservation creation and lookup, pharmacy token login, private reservation listing, public catalog reads and Swagger UI; each returned its asserted status. `TESTING.md` records each CRUD result and the Newman totals.

The current Django suite ran 23 tests successfully (`manage.py test core`), including concurrent SQLite reservations, reservation throttling and protected deletes. `manage.py check` reported no issues during that run. Prior recorded checks include schema validation, Node syntax checks and two client translation tests; Docker and GitHub Actions were not run locally. Browser screenshots below were captured from the local app with fictional seeded data. The project does not claim a production deployment or a full security audit.

## 10. Screenshots showing successful service execution and client communication

The following images were captured from the running local app using fictional seeded data on 2026-12-24. They show public client communication with search, map results, reservation lookup and dashboard CSV feedback.

![Public search results and OpenStreetMap map](screenshots/search-results-map.png)

![Generated fictional pickup code](screenshots/reservation-code.png)

![Pharmacy dashboard](screenshots/dashboard.png)

![CSV import with a row-level validation error](screenshots/csv-row-errors.png)

## 11. Challenges encountered and solutions

Concurrent SQLite reservation requests can contend for a write lock. The service retries transient lock errors and uses a transactional stock update; the automated concurrency test passed. Reservation history protects related records from deletion, so the API returns a clear validation response rather than an internal server error. CSV import validates the file and reports row-level issues. A simple per-phone and per-IP limit reduces repeated reservation abuse, but the phone number is not verified. The current report does not claim scheduled background expiry, production deployment or comprehensive browser automation.

## 12. Conclusion

PillPoint demonstrates a RESTful service, relational data model, token-protected operations, public search and a browser client for a fictional pharmacy dataset. Its observed tests and Postman results are recorded above and in `TESTING.md`. Remaining limitations include missing API pagination, no single uniform error schema, no production deployment check and the need for native-speaker proofreading of Amharic text. These remain limitations or future work, not implemented features.
