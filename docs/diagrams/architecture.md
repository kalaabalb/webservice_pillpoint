# PillPoint architecture

```mermaid
flowchart LR
  Patient[Patient browser] -->|HTML CSS JavaScript| Client[Plain client]
  Pharmacy[Pharmacy staff browser] --> Client
  Client -->|JSON HTTPS /api/v1| API[Django REST Framework]
  API --> Auth[Token authentication]
  API --> Services[Search, reservation, CSV and stock history services]
  Services --> DB[(SQLite)]
  Admin[Administrator] -->|Django admin| API
  Client -->|Leaflet tiles| OSM[OpenStreetMap tile service]
```

The browser client is a static folder. Django owns the JSON API and database. The current deployment configuration uses Django's development server in Docker, so production deployment still needs a production WSGI server and HTTPS setup.
