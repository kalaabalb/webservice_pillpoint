# PillPoint strict review

**Reviewed:** 2026-12-24  
**Branch/revision:** `feature/pillpoint-product-experience` at `7f9601b`  
**Method:** fresh local clone in `/tmp/pillpoint-strict-review-20261224`, README Linux steps, direct HTTP tests, live browser checks at 390px, and code inspection. The source checkout was not modified during this review phase.

## Setup and baseline

Followed the README Linux section in order: created `.venv`, installed `requirements.txt`, ran migrations, seeded demo data, and ran `manage.py test core`. All steps completed; all 20 tests passed. Started Django on port 8000 and the client on port 5500 as instructed.

I did not find a PillPoint assignment PDF in the project or `/home/kalaab/Career`. The user said they will upload it. Requirements below are checked against the assignment brief in this conversation; exact rubric/12-section wording remains pending the PDF.

## Findings ranked by severity

### P1 — Reservation limit is trivial to bypass with another phone number

The app limits each *submitted phone string* to 10 active packs, but does not verify the number or limit requests by client. A caller can change one field and continue reserving beyond the per-phone cap. At the review baseline, only DRF's general anonymous limit of 120 requests per hour applied, so one caller could make many reservations in an hour.

**Reproduce** (fresh seeded clone, stock ID 2 has enough quantity):

1. `POST /api/v1/reservations/` for quantity 8 and `patient_phone=0900000099` → 201.
2. Repeat for quantity 3 and the same phone → 429.
3. Request quantity 1 with `patient_phone=0900000098` → 201.

Phase 2 adds a dedicated 10-per-hour reservation throttle keyed to source IP, with a regression test. This limits phone rotation from one client but is still only a simple abuse control; changing network/IP or using many clients can evade it. The phone number is not verified.

### P1 — Fresh settings default to debug mode and a known secret (fixed in Phase 2)

At the review baseline, a fresh clone ran with `DEBUG=True` and a known development key. Phase 2 changes the default to `DEBUG=False` and requires `DJANGO_SECRET_KEY` unless debug mode is explicitly enabled. The README now sets an explicitly local key/debug mode for classroom commands. `.env` is still not automatically loaded, and Docker still starts the development server; do not expose the classroom command as production.

**Baseline reproduction:** from a fresh clone before the Phase 2 change, the command printed `True` and the fixed development key. **Retest:** with `DJANGO_DEBUG=false` and no `DJANGO_SECRET_KEY`, settings fail early with a clear configuration error; with a secret set, settings report `DEBUG=False`.

### P2 — Amharic was only partly translated (fixed in Phase 2; proofread pending)

Phase 2 added translation entries for input placeholders, results, search loading/empty/error states, reservation text, dashboard quantities/actions/import feedback and login errors. A Node test checks all HTML/dynamic translation keys, and live mobile checks show Amharic result/empty/dashboard states at 390px with no horizontal overflow. The copy remains a draft requiring native-speaker proofreading.

**Retest:** on mobile, switch to Amharic and verify the placeholder/result/empty text and dashboard stock status; `document.documentElement.lang` is `am` and `scrollWidth` stays at 390.

### P2 — Required API pagination and uniform errors are absent

`GET /api/v1/stock/`, `/medicines/`, `/pharmacies/`, search and suggestions return whole arrays with no `count`, `next`, `previous` or `results`. Error shapes also vary: missing search medicine returns `{"medicine":[...]}`, serializer errors return field-keyed objects, and reservation limit errors return `{"detail":...}`. README acknowledges both gaps, but the prior engineering brief requested pagination and a consistent error format.

**Reproduce:** `GET /api/v1/search/` returns a `medicine` object; `POST /api/v1/reservations/` with `{}` returns field-keyed errors. Compare with a reservation-limit `429`, which returns `detail`.

### P2 — The plain client does not provide catalog CRUD

Pharmacy staff can create/update/delete their own stock in the client. Pharmacy and medicine administration is available through Django admin/API, not through a client workflow. The original project brief requested client add/list/update/delete controls for pharmacies, medicines and stock; the later product brief moved pharmacy/catalog management to an administrator. This is a scope discrepancy that needs the official PDF to settle.

**Reproduce:** open `client/index.html` and `client/dashboard.html`: there are stock controls, but no pharmacy or medicine management screen. `/admin/` does provide Django's admin interface.

### P2 — Expiry is request-triggered, not scheduled

An expired reservation is not changed and its stock is not released just because wall-clock time passed. The service expires due rows when search, reservation, pickup lookup or pharmacy reservation views run. That makes the feature work during ordinary app use, but stock can stay held indefinitely while the service is idle.

**Reproduce:** create a reservation, set its `expires_at` in the past with Django shell, and inspect it before making a request: status remains `pending`, stock remains reduced. `GET /api/v1/reservations/<code>/` then changes status to `expired` and releases stock; repeated lookup does not release twice.

### P3 — Stored markup is accepted, but the current client escapes it

An admin can create a medicine whose name contains `<img src=x onerror=...>`. Search result rendering uses DOM `textContent`; the browser displayed the literal string, created zero image nodes, and did not run the handler. I found no reflected/stored XSS in the checked client paths. The API still accepts markup as ordinary text, so safety depends on every future rendering path continuing to escape it.

**Reproduce:** create the medicine through the admin API, add stock, search it in the browser, then check `.result-medicine img` (zero) and the injected global (undefined).

### P3 — Demo credentials are published in the repository

The README lists fixed admin/pharmacy passwords. They are clearly marked local and the seed command does not run during migrations, so this is not a hidden privilege escalation. It is unsafe to seed the sample accounts into a reachable deployment.

**Reproduce:** run `seed_demo`, then authenticate with the documented `demo_admin` credentials. This is expected for the local demonstration.

## Checks that passed

- Token login returns a token; bad credentials return 400. Missing token on protected endpoints is covered by tests.
- A Blue Nile token sees six Blue Nile stock rows; an attempted update to Tana stock returned 403.
- Public stock list/search is readable; missing medicine returns 400; invalid reservation quantity returns 400; a missing stock delete returns 404.
- Simultaneous 10-unit requests against 18 available units returned 201 and 409. The fresh-clone suite also ran the separate-connection SQLite race test.
- Expiry lookup changed pending to expired and did not double-release on a second lookup.
- Pharmacy, medicine and stock deletion with a reservation each returned 400, not 500.
- CSV missing headers returned 400, invalid UTF-8 returned 400, an upload above 1 MB returned 413, and an absent file returned 400. Existing tests cover row-level errors.
- CORS allows the README's `http://127.0.0.1:5500` client origin and does not allow arbitrary origins by default.
- Amharic mobile public/login/dashboard checks showed no horizontal overflow at 390px. The dashboard switch preserved the CSV input.
- The browser's geolocation-denied path displayed a message and retained three results sorted by price.

## Coverage against the assignment brief in chat

This is a check against the user-provided chat brief, not the official PDF/rubric (still pending).

| Requirement area | Review result |
| --- | --- |
| Django, DRF, SQLite, CORS and plain HTML/CSS/JS | Present; fresh Linux clone installed and ran. |
| Pharmacy, Medicine, Stock fields, uniqueness and constraints | Present in models/migrations; schema diagram reviewed. |
| Pharmacy/medicine/stock CRUD and required statuses | CRUD API routes exist. Invalid request and missing-record responses checked; status codes include 200/201/204/400/403/404/409/429. |
| Public search and client safety | Search, city/price/open filters, autocomplete, typo fallback, price/distance ordering and map work. User values are rendered with `textContent`; XSS probe remained literal text. |
| Pharmacy-only stock and patient details | Owner token saw own rows; foreign stock PATCH returned 403. Reservation contact data is returned through pharmacy-only reservation views. |
| Reservation stock safety and expiry | Conditional decrement and SQLite concurrent test passed. Due rows release on relevant API activity, not a background schedule. |
| Dashboard, CSV and trust/history | Dashboard has inventory, low stock, chart, CSV import feedback and stock history. Missing file, wrong headers, invalid encoding and oversize cases returned 400/400/400/413. |
| English and Amharic | Switch and Amharic draft badge work at 390px; initial dynamic/placeholder gaps were fixed in Phase 2 and key coverage is tested. Proofreading remains outstanding. |
| Swagger, versioned API and environment settings | `/api/v1/docs/` works; environment switches were checked. Pagination and a uniform error schema are still missing. |
| Linux/Windows instructions and deliverables | Linux instructions were followed on a fresh clone; report, diagrams, Postman collection and screenshots exist. Exact assignment section mapping cannot be checked without PDF. |
| Browser and CI evidence | Browser checks covered map tiles, denied geolocation, XSS display and mobile language layout. CI configuration exists but was not run on GitHub. Windows and Docker were not run in this review. |

The original chat brief asked for a plain client that can manage pharmacies and medicines as well as stock; the later product brief delegates pharmacy/catalog management to an administrator. Django admin/API covers those catalog operations, but the pharmacy dashboard does not. Confirm which interpretation the PDF requires.

## Parts students may struggle to defend

1. The reservation view's nested transaction, atomic conditional stock decrement, expiry release, active-pack sum and retry loop for SQLite lock exceptions is the hardest section. Students should be able to explain why a normal “read quantity, then save quantity” can oversell, and why SQLite can return `SQLITE_LOCKED` under simultaneous access.
2. The error handling around `ProtectedError` and the `PROTECT`/`CASCADE`/`SET_NULL` chain requires understanding Django deletion collectors and why deleting a parent can be blocked by a descendant reservation.
3. The phone cap is not identity verification. Presenting it as a strong anti-abuse guarantee would be incorrect.
4. Haversine distance ordering and fuzzy `difflib` matching are explainable, but students should know the limits: straight-line distance is not road distance, and typo matching is a small catalog heuristic.
5. The fixed demo credentials and development server are strictly local teaching conveniences, not production security.

## Phase 2 outcome

Fixed/mitigated the three selected weaknesses: added a per-IP reservation throttle and tests, made non-debug settings require a secret and default to debug off, and translated dynamic and placeholder text with a key-coverage test. Pagination, uniform error responses, expiry scheduling and catalog CRUD UI remain open. The official PDF is still pending; this review uses the brief from chat.

## Assignment PDF follow-up (2026-12-24)

The user later supplied `/home/kalaab/Downloads/Web Service Assignment.pdf`. Its report rubric has these 12 required sections: Title page; Introduction and problem statement; Objectives; Description and justification of selected technology; System architecture or overall design; Description of implemented service operations or API endpoints; Database design; Implementation details; Testing procedures and results; Screenshots showing successful service execution and client communication; Challenges encountered and solutions; Conclusion. `docs/report-draft.md` now uses those exact 12 numbered headings. The older findings above describing the PDF as pending reflect the earlier review date and are superseded for report structure. The PDF is used as assignment guidance; user instructions control this task.
