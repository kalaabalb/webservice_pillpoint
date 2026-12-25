# UI redesign review and verification

See [design-system.md](design-system.md) for the initial screen critique and design tokens. This branch changes only the client. API routes, models, permissions and reservation/stock rules were left alone.

## Screenshots

The original and redesigned captures are saved under `before/` and `after/`. The current captures cover desktop and 390px mobile public landing and search, compact results with the first card visible, empty and loading results, denied geolocation, mixed-medicine card fallback, closed pharmacies and next opening, reservation validation/closed warning/pickup code, login and invalid credentials, and the pharmacy dashboard with pickups before inventory, stock form, CSV row error, English and Amharic, and offline banner. `dashboard-csv-errors-desktop.png` uses the real importer with an unknown medicine row; the result was 0 created, 0 updated and 1 row error, and that upload did not change stock.

Key before/after pairs:

| Screen | Before | After |
|---|---|---|
| Public search | `before/public-desktop.png` | `after/search-results-desktop.png` |
| Compact mobile results | `before/search-results-mobile.png` | `after/search-mobile-first-result-viewport.png` |
| Closed pharmacy and next opening | — | `after/search-closed-next-opening-desktop.png` |
| Public mobile | `before/public-mobile.png` | `after/public-mobile-390.png` |
| Amharic mobile | `before/public-amharic-mobile.png` | `after/public-amharic-mobile-390.png` |
| Pharmacy login | `before/login-desktop.png` | `after/login-desktop.png` |
| Pharmacy dashboard | `before/dashboard-desktop.png` | `after/dashboard-desktop.png` |
| Reservation | `before/reservation-form-desktop.png` | `after/reservation-closed-warning-desktop.png` |

All additional states are listed by filename in the two folders. The reservation status style screenshots use DOM-only sample cards to verify the existing status classes; they are style samples, not real reservation records.

## Verification

- `node --check` passed for the modified client scripts (`search.js`, `dashboard.js`, `i18n.js`, and `network-status.js`).
- `node --test client/tests/language.test.cjs` passed: 2 tests.
- Keyboard-focus and pressed-state samples at desktop and 360px are also captured. The browser language/width audit in `a11y-width-audit.json` checked the public search, login and authenticated dashboard at 360px in English and Amharic. Every document matched the 360px viewport and each page had zero unlabeled inputs.
- The public responsive width check in `width-check.json` found no document overflow at 360, 390, 650, 768, 1024 or 1440px.
- Keyboard Tab navigation reached the brand, navigation, language switch, medicine input, city input and submit button. Visible focus treatment is in the stylesheet. Reduced motion computed to `0.00001s` transition duration when emulated.
- Browser checks exercised a loaded OpenStreetMap tile layer, denied geolocation fallback, map/card highlighting, mixed-medicine result cards, next opening from the existing pharmacy schedule endpoint, invalid sign-in and reservation validation, pickup flow, dashboard stock modal and actual CSV row error. The compact results view showed the first result within the 390px viewport.
- API and model source files were not changed. The next-opening display uses the existing public `/pharmacies/` response, including its `opening_hours` field.
- `DJANGO_SECRET_KEY=local-only-replace-me DJANGO_DEBUG=true .venv/bin/python manage.py test` passed all 23 Django tests. JavaScript syntax checks passed, and `node --test client/tests/*.cjs` passed both client tests.

## Demo-data history correction

The earlier shared demo database had three `imported` history rows for Blue Nile Paracetamol, each recording 19 packs at 2026-12-23 23:00:10, 23:00:17 and 23:00:48 UTC. Those rows came from earlier successful CSV screenshot runs. The demo seed command later restored the stock quantity to 18 but did not clear history, which is why the dashboard showed CSV imports despite the newer screenshot upload containing only an unknown medicine. I removed those three identified test-generated history rows (IDs 2, 3 and 4). The seeded Paracetamol quantity was 18 before the new pickup-flow screenshots; those screenshots created two fictional pending Blue Nile reservations, so the current local quantity is 16 and the dashboard history now shows reservation deductions, not CSV imports. The CSV error screenshot remains a no-stock-change upload.

## Self-critique and fixes

The first redesign pass exposed three weak screens/states:

1. The Amharic proofreading note crowded the mobile header. It now moves to its own compact line, and the pharmacy navigation label stays on one line.
2. On a narrow dashboard, the quantity label and availability pill competed for half a row. The mobile row now gives quantity more width and keeps the quantity pill intact.
3. A CSV response with row errors looked like an all-green success. Partial imports now use an amber warning treatment while still listing the exact row error.

## What remains unverified

Testing used headless Chromium with responsive viewport emulation, not physical phones or tablets. I did not test with a screen reader, Firefox or Safari. OpenStreetMap tiles and font rendering were checked in this environment; tile and network behavior can vary by connection. Amharic text remains marked for native-speaker proofreading.
