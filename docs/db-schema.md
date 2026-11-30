# DriveShare – Database Schema

**Team:** Hussein, Mohammad Hider Ahmad, Mohamed Alhmood

Tables, columns, and what each one is for. Updated in the same PR as any schema change.
The source of truth is [`driveshare/schema.sql`](../driveshare/schema.sql).

## Conventions

- **Money** is stored as `INTEGER` cents (`4500` = $45.00), never floats.
- **Timestamps** are UTC text in one fixed format: `2026-11-30T21:15:00Z`. A `CHECK`
  constraint rejects anything else, so local time can't sneak in. The browser converts
  to local time for display.
- **Foreign keys** are switched on for every connection (`PRAGMA foreign_keys = ON`).
- **Rebuilding:** `python -m flask --app driveshare reset-db` drops everything, recreates it, and loads the demo data.

## Diagram

```mermaid
erDiagram
    users ||--o{ cars : "owns"
    users {
        INTEGER id PK
        TEXT full_name
        TEXT email UK
        TEXT password_hash
        INTEGER balance_cents
        TEXT created_at
    }
    cars {
        INTEGER id PK
        INTEGER owner_id FK
        TEXT model
        INTEGER year
        INTEGER mileage
        TEXT vehicle_type
        TEXT pickup_location
        INTEGER daily_price_cents
        TEXT created_at
        TEXT updated_at
    }
```

## `users`

Everyone who signs up. There's no separate owner/renter role: anyone with a car listed is
an owner, and anyone can rent. That matches how Turo works.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | Auto-increment. |
| `full_name` | TEXT | Shown on listings, messages, and reviews. |
| `email` | TEXT, unique | Login name. `COLLATE NOCASE`, so case doesn't create duplicate accounts. |
| `password_hash` | TEXT | Werkzeug scrypt hash. Never the raw password. |
| `balance_cents` | INTEGER | Simulated wallet for the payment feature. `CHECK >= 0`. |
| `created_at` | TEXT | UTC timestamp. |

## `cars`

One row per listed car. Availability windows and the optional listing attributes are
added in `feature/listing-builder`.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | Auto-increment. |
| `owner_id` | INTEGER FK → `users.id` | `ON DELETE CASCADE`: deleting a user removes their listings. |
| `model` | TEXT | Make and model, e.g. "Toyota Camry". |
| `year` | INTEGER | `CHECK` between 1950 and 2100. |
| `mileage` | INTEGER | `CHECK >= 0`. |
| `vehicle_type` | TEXT | One of `sedan`, `suv`, `truck`, `coupe`, `minivan`, `convertible`. Used by the search filters. |
| `pickup_location` | TEXT | City/area where the renter picks it up. Indexed for search. |
| `daily_price_cents` | INTEGER | `CHECK > 0`. |
| `created_at` | TEXT | UTC timestamp. |
| `updated_at` | TEXT | UTC timestamp. Bumped on price/availability changes. |

**Indexes:** `idx_cars_location (pickup_location)` for search, and `idx_cars_owner (owner_id)` for "my listings".
