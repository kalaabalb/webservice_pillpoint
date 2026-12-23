# Database design

```mermaid
erDiagram
  PHARMACY ||--o{ STOCK : lists
  MEDICINE ||--o{ STOCK : describes
  PHARMACY ||--o{ OPENING_HOURS : sets
  STOCK ||--o{ RESERVATION : reserves
  PHARMACY ||--o{ STOCK_HISTORY : records
  MEDICINE ||--o{ STOCK_HISTORY : snapshots
  USER ||--o| PHARMACY : owns
  PHARMACY {
    int id PK
    string name
    string city
    string address
    string phone
    decimal latitude
    decimal longitude
  }
  MEDICINE {
    int id PK
    string name
    string strength
    string description
  }
  STOCK {
    int id PK
    int pharmacy_id FK
    int medicine_id FK
    int quantity
    decimal price
    datetime updated_at
    datetime last_confirmed_at
  }
  RESERVATION {
    int id PK
    int stock_id FK
    string pickup_code UK
    string patient_name
    string patient_phone
    int quantity
    string status
    datetime expires_at
  }
  OPENING_HOURS {
    int pharmacy_id FK
    int weekday
    time opens_at
    time closes_at
    boolean closed
  }
  STOCK_HISTORY {
    int id PK
    int pharmacy_id FK
    int medicine_id FK
    string action
    int quantity_before
    int quantity_after
    decimal price_before
    decimal price_after
    datetime recorded_at
  }
```

Uniqueness rules: medicine name plus strength, pharmacy plus medicine stock, and pharmacy plus weekday hours. Reservation details are only exposed to the owning pharmacy endpoint.
