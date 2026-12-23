# PillPoint demo script (about 6 minutes)

1. Start the Django service and static client using README instructions. Open the public page and switch to Amharic; point out the draft proofreading badge.
2. Search `paracetamol`, try the `Paracetmol` typo, filter by city and price, and toggle Open now. Explain that open-now uses the configured pharmacy hours and Addis Ababa time zone.
3. Allow location and choose nearest, then repeat with location denied. Explain that the search remains usable and falls back to price ordering.
4. Make a pickup request using a fictional patient name and phone. Record the generated code and show the public status lookup.
5. Sign in as the pharmacy listed in the result. Show that its pickup queue contains patient details. Confirm and complete the request.
6. Update quantity, show freshness/history and low-stock indicators. Import a CSV with one valid and one invalid row to demonstrate row-level feedback.
7. End with Swagger at `/api/v1/docs/`, the database diagram, and the test results in `TESTING.md`.

Demo records are fictional. Avoid entering real patient information.
