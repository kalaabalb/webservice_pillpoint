# PillPoint: A RESTful Web Service for Locating Available Medicines in Ethiopian Pharmacies

**University Web Services assignment — report draft**  
**Group:** Abrham Chernet, Bilal Worku, Solomon Temesgen, Kalaab Alebachew, Nathan Tibebu, Mahider Samuel

> The assignment's official 12 section headings were not supplied in this workspace. These 12 conventional headings are a draft structure and should be replaced/reordered to match the lecturer's rubric. Do not treat the suggested member speaking roles in `EXPLAIN.md` as confirmed work allocation.

## 1. Abstract

PillPoint is a Django REST Framework service with a plain browser client for searching medicine listings by name and city, comparing prices, viewing pharmacy map locations, and requesting pickup. Pharmacy staff use token-protected endpoints and a dashboard to maintain stock and process reservations. The project uses SQLite for an explainable university implementation.

## 2. Introduction

A person may need to contact or visit several pharmacies to learn whether a medicine is available. PillPoint demonstrates how a REST API can make pharmacy-entered availability searchable. Search information can become old, so the interface exposes confirmation times and warnings.

## 3. Problem statement

The project addresses the difficulty of discovering which participating pharmacy lists a requested medicine and at what price. It does not establish that a medicine is clinically appropriate or guarantee physical stock.

## 4. Objectives

The objectives are to model pharmacies, medicines and stock; expose REST endpoints; protect pharmacy operations; offer public search and map results; and demonstrate reservation, import and audit-style workflows.

## 5. Scope and requirements

The implemented scope includes public search, city and price filters, opening hours, typo suggestions, map and distance sorting, pickup requests, token login, pharmacy stock management, CSV import, stock-history display and fictional seed data. The system is a class project and does not integrate with pharmacy point-of-sale systems, payment processors, national medicine registries or clinical decision tools.

## 6. Architecture and technologies

The static client uses HTML, CSS and JavaScript. Django and DRF provide JSON endpoints, validation and permissions. SQLite is the database. Leaflet renders map results, and OpenStreetMap supplies tiles. Swagger UI is generated with drf-spectacular. The architecture diagram is in `diagrams/architecture.md`.

## 7. Database design

The main entities are Pharmacy, Medicine, Stock, OpeningHours, Reservation and StockHistory. Stock has unique pharmacy/medicine pairs and stores quantity, price and confirmation timestamp. Reservation references stock and stores pickup code, quantity, patient contact details, status and expiry. See `diagrams/database.md` for the relationship diagram.

## 8. API and implementation

The API is available under `/api/v1/` and legacy `/api/` aliases remain. Pharmacy and medicine catalog writes are admin-only. Stock writes are tied to an authenticated pharmacy or admin. Search and suggestions are public. Pickup creation reserves quantity in a transaction, retries transient SQLite lock contention, and applies a configurable 10 active-pack cap per phone; pharmacy status changes are ownership-checked. Swagger is at `/api/v1/docs/`.

## 9. Client and user workflows

The public page supports search, filters, price/distance sorting, map results and pickup requests. The pharmacy dashboard shows stock, low-stock and old-confirmation warnings, recent history, pickup requests, a quantity chart and CSV import feedback. The English/Amharic switch translates static and dynamic client copy; Amharic text is marked for proofreading and still needs a native-speaker review.

## 10. Security and data handling

Token authentication and pharmacy ownership checks protect staff workflows. Public pickup lookup omits patient contact information. Django settings can read a secret key, debug setting, allowed hosts, CORS origins and throttle rates from environment variables. The demo data and contact details are fictional. This repository does not demonstrate a production deployment or security audit.

## 11. Testing and results

Ran `.venv/bin/python manage.py check` successfully. Ran `.venv/bin/python manage.py test core`: 23 tests passed, including simultaneous SQLite reservations, reservation IP throttling and settings checks. The race test passed five consecutive isolated runs. Ran `.venv/bin/python manage.py spectacular --validate --file /tmp/pillpoint-final.yaml` without schema validation errors. Ran Node syntax checks and the two-test client translation key suite passed, as did `git diff --check`. Earlier browser work verified denied-geolocation fallback and exercised reservation ownership/lifecycle. This pass captured public landing desktop/mobile, login desktop, Bahir Dar results with loaded OSM tiles, a generated pickup code, a seeded pharmacy dashboard, and actual CSV row-level error feedback (images below). Docker and GitHub Actions were not run locally.

## 12. Conclusion and future work

The repository demonstrates core REST, data modeling, ownership, reservation and client patterns. Remaining engineering work includes API pagination, a consistent error format, production server configuration, broader browser regression coverage and native Amharic proofreading. Further work could add scheduled expiry processing and operational deployment monitoring. These are future tasks, not implemented claims.

## References

- Django project documentation: https://docs.djangoproject.com/
- Django REST Framework documentation: https://www.django-rest-framework.org/
- Leaflet documentation: https://leafletjs.com/reference.html
- OpenStreetMap: https://www.openstreetmap.org/


## Screenshot appendix

The following images were captured from the running local app using fictional seeded data on 2026-12-24.

![Public search results and OpenStreetMap map](screenshots/search-results-map.png)

![Generated fictional pickup code](screenshots/reservation-code.png)

![Pharmacy dashboard](screenshots/dashboard.png)

![CSV import with a row-level validation error](screenshots/csv-row-errors.png)
