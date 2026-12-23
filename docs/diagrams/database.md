# Database design (matches `core/models.py`)

```mermaid
erDiagram
  AUTH_USER o|--o| PHARMACY : owns
  AUTH_USER o|--o{ STOCK_HISTORY : actor
  PHARMACY ||--o{ OPENING_HOURS : has
  PHARMACY ||--o{ STOCK : lists
  MEDICINE ||--o{ STOCK : identifies
  STOCK ||--o{ RESERVATION : holds
  STOCK o|--o{ STOCK_HISTORY : source
  PHARMACY o|--o{ STOCK_HISTORY : snapshot_owner
  MEDICINE o|--o{ STOCK_HISTORY : snapshot_medicine
  PHARMACY {
    bigint id PK
    varchar name
    varchar city
    varchar address
    varchar phone
    bigint owner_id FK "nullable, unique, SET_NULL"
    float latitude "nullable"
    float longitude "nullable"
  }
  MEDICINE {
    bigint id PK
    varchar name
    varchar strength
    text description "blank allowed"
    constraint unique_medicine_name_strength
  }
  STOCK {
    bigint id PK
    bigint pharmacy_id FK "CASCADE"
    bigint medicine_id FK "CASCADE"
    int quantity ">= 0"
    decimal price "> 0"
    datetime updated_at
    datetime last_confirmed_at
    constraint unique_pharmacy_medicine_stock
  }
  OPENING_HOURS {
    bigint id PK
    bigint pharmacy_id FK "CASCADE"
    smallint weekday "0 Monday to 6 Sunday"
    time opens_at "nullable when closed"
    time closes_at "nullable when closed"
    boolean is_closed
    constraint unique_pharmacy_opening_day
  }
  RESERVATION {
    bigint id PK
    bigint stock_id FK "PROTECT"
    varchar patient_name
    varchar patient_phone
    int quantity ">= 1"
    varchar pickup_code UK
    varchar status
    datetime expires_at
    datetime created_at
    datetime updated_at
  }
  STOCK_HISTORY {
    bigint id PK
    bigint stock_id FK "nullable, SET_NULL"
    bigint pharmacy_id FK "nullable, SET_NULL"
    bigint medicine_id FK "nullable, SET_NULL"
    bigint actor_id FK "nullable, SET_NULL"
    varchar pharmacy_name
    varchar medicine_name
    varchar medicine_strength
    varchar action
    int quantity_after
    decimal price_after "nullable"
    datetime recorded_at
  }
```

`Reservation.stock` uses `PROTECT`: stock cannot be deleted while reservations refer to it. Because pharmacy and medicine deletion cascades through stock, those deletes are protected too when a reservation exists. `StockHistory` keeps snapshot names and quantities; its nullable foreign keys use `SET_NULL`, so history does not block deletion by itself. A reservation can still prevent deleting the stock it references. `Pharmacy.owner` is optional and one-to-one; deleting the auth user sets that link to null.
