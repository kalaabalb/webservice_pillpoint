# PillPoint: explain it simply

PillPoint helps a person find a medicine listed by a nearby pharmacy. It is a university demonstration, not a medical advice service. Search results are based on pharmacy-entered information, and older confirmations are marked.

## How the pieces fit

- The browser pages in `client/` are ordinary HTML, CSS and JavaScript. They call Django with `fetch()` and build user content with DOM methods such as `textContent` to avoid interpreting names as HTML.
- Django REST Framework (DRF) validates JSON, checks permissions, runs business rules and serializes database records as JSON.
- SQLite stores the records in one local database file. Django migrations describe changes to that database.
- Token authentication gives pharmacy staff an API identity. The stock and reservation views filter or check ownership before exposing private data.
- Leaflet draws the map. OpenStreetMap provides map tiles; pharmacy coordinates are entered into the project data.

## Main records

`Pharmacy` and `Medicine` are catalog records. `Stock` joins them and stores quantity and price. One pharmacy has at most one row for a medicine. A `Reservation` temporarily holds some stock and has a pickup code and expiry. `StockHistory` is an audit-style record of quantity/price changes. `OpeningHours` stores a weekday schedule.

## Likely teacher questions

**Why use a separate Stock table?** A medicine can be held by many pharmacies, and each pharmacy has different quantity and price. Stock is the many-to-many relationship with extra fields.

**How do you stop two patients reserving the last item?** The reservation service conditionally subtracts quantity in a database transaction. If SQLite reports a transient table/database lock, the request retries the full operation a few times. If the conditional update affects no row, there was not enough stock, so it returns a conflict response.

**How is a pharmacy prevented from seeing another pharmacy's patient details?** The authenticated user's linked pharmacy is used to filter reservation rows. A status update checks the same ownership and returns 403 for another pharmacy.

**Why store a pickup code?** It lets the patient refer to a request without an account. The public lookup only returns safe status details; patient name and phone are returned only in the pharmacy's protected queue.

**Can one phone reserve repeatedly?** There is a configurable cap of ten active packs per submitted phone number, plus a 10-request/hour IP throttle. This is a simple abuse speed limit. The project does not verify phone ownership, and an IP throttle is not strong identity proof.

**What happens when a reservation expires?** The expiry service marks pending/confirmed due reservations expired and returns their reserved quantity. It is run by relevant API activity; this is not a background scheduler.

**What does a stale warning mean?** A stock confirmation older than seven days is marked as old. This is a warning, not proof the quantity is wrong.

**How does typo search work?** The service first uses a normal case-insensitive substring search. When no result is found, it compares catalog names with Python's `difflib` close-match helper. This is a small catalog-friendly approach, not a large search engine.

**Does Open now use live GPS?** No. It uses the pharmacy's saved opening-hours schedule and the server's configured Addis Ababa time zone. GPS is only used for distance ordering on the public page.

**Why is SQLite suitable here?** It is easy to install and explain for a small class project. A larger multi-user deployment should evaluate a server database and real production operations.

**Why token authentication?** Pharmacy pages send a token with protected API calls. Public search does not need login. A staff account is linked to one pharmacy.

**Are tests the same as deployment proof?** No. Automated tests verify application behavior in Django's test database. Docker and CI files exist, but this report only states commands actually run locally.

**What remains incomplete?** API pagination and a consistent error-response envelope have not been implemented. The container currently starts Django's development server. Amharic copy needs native-speaker proofreading, and browser verification of every page is not claimed for this stage.

## Suggested speaking roles

These are suggested topic assignments for rehearsal, not a claim about who wrote each part.

- Abrham Chernet — architecture and request flow.
- Bilal Worku — data model, constraints and migrations.
- Solomon Temesgen — authentication, ownership and privacy.
- Kalaab Alebachew — search, filters and map.
- Nathan Tibebu — reservations, transactions and expiry.
- Mahider Samuel — client UI, CSV import, testing and demo.

All members should be able to explain the full request flow and the limitations above.
