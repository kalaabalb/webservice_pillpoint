# Testing and Postman guide

## Automated checks actually run

On 2026-12-24, with local development settings (`DJANGO_SECRET_KEY=local-only-replace-me`, `DJANGO_DEBUG=true`):

- `manage.py test core` — passed, 23 tests.
- `manage.py check` — no issues (also reported at test startup).
- Newman collection run — 24 requests executed, 24 test scripts passed, 27 assertions passed, 0 failed. The local server used the seeded fictional demo database.
- Earlier recorded checks: drf-spectacular schema validation passed; Node syntax checks passed; `node --test client/tests/language.test.cjs` passed (2 tests); `git diff --check` passed. Docker and GitHub Actions were not run locally.

## Postman collection run

Import `postman/PillPoint.postman_collection.json`. Set `baseUrl` to `http://127.0.0.1:8000/api/v1`, start the server with the README's local settings, and seed demo data. Run the whole collection in order. It first obtains a staff token from the fictional `demo_admin` account, then creates and removes temporary pharmacy and medicine records. It uses a public search result to create and look up a fictional pickup request, then logs in as `demo_blue_nile` for the private pharmacy request. Tokens and created IDs are saved automatically as collection variables.

Recorded local Newman results (2026-12-24):

| Resource | Request | Expected and observed status |
|---|---|---:|
| Pharmacy | Staff token login | 200 |
| Pharmacy | Create | 201 |
| Pharmacy | List | 200 |
| Pharmacy | Get created ID | 200 |
| Pharmacy | Update | 200 |
| Pharmacy | Delete | 204 |
| Pharmacy | Invalid input | 400 |
| Pharmacy | Missing ID | 404 |
| Medicine | Create | 201 |
| Medicine | List | 200 |
| Medicine | Get created ID | 200 |
| Medicine | Update | 200 |
| Medicine | Delete | 204 |
| Medicine | Invalid input | 400 |
| Medicine | Missing ID | 404 |

The remaining nine collection requests also passed: public search (200), suggestions (200), reservation creation (201), pickup lookup (200), pharmacy token login (200), private reservation list (200), public medicines (200), public pharmacies (200), and API documentation (200). Newman summary: 24 requests, 27 assertions, no failures. The CRUD create/update/delete operations used temporary demo records; the reservation request created one fictional reservation in the seeded local database.

## Screenshots for report

Captured screenshots in `docs/screenshots/`: public landing desktop/mobile, login desktop, Bahir Dar search results with loaded map tiles, generated pickup code, seeded pharmacy dashboard and CSV row-level error feedback. The report draft embeds the four requested product-flow screenshots. A Postman UI screenshot was not captured; the actual collection run and response statuses are recorded above.

## Reservation safety regressions

The core suite includes a `TransactionTestCase` that issues two reservation POSTs concurrently through separate connections against SQLite. With five units available and two four-unit requests, it requires exactly one `201`, one `409`, one saved reservation and one unit left. A repeated-request test verifies a further request returns `429` after the active phone limit, without changing stock. A deletion test creates a reservation, then tries deleting its stock, pharmacy and medicine; each returns `400` with a reservation-related explanation and the records remain.

The phone cap is a simple identifier-based guard. The app does not verify phone ownership, so it is not identity proof. The reservation endpoint also uses a scoped in-process DRF throttle of 10 POSTs/hour per source IP; this does not coordinate across multiple server processes.

## Other documented checks and limits

Settings tests verify `DEBUG=False` refuses to start without `DJANGO_SECRET_KEY`, and that a supplied key starts in non-debug mode. Client translation tests check static and dynamic English/Amharic keys; browser checks at 390px verified selected translated text without horizontal overflow. Amharic text still needs native-speaker proofreading. Docker and GitHub Actions were not run locally, and no production deployment was verified.
