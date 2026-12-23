# Use cases

```mermaid
flowchart LR
  Patient((Patient)) --> Search[Search availability and filter results]
  Patient --> Map[View locations and sort nearby]
  Patient --> Reserve[Request pickup code]
  Patient --> Lookup[Look up pickup status]
  Staff((Pharmacy staff)) --> SignIn[Sign in with token]
  Staff --> Stock[Add, edit, remove pharmacy stock]
  Staff --> Import[Import stock CSV]
  Staff --> Pickup[Confirm, reject or complete pickup]
  Staff --> History[Review stock history and alerts]
  Admin((Administrator)) --> Catalog[Manage pharmacies and medicines]
  Admin --> Demo[Create fictional demo data]
```
