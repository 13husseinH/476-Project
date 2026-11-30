# Database Schema

```mermaid
erDiagram
    users ||--o{ cars : "owns"
    cars ||--o{ car_availability : "is available"
    cars ||--o{ bookings : "is booked"
    users ||--o{ bookings : "rents"
    bookings ||--o| payments : "paid by"
    users ||--o{ notifications : "receives"
    users ||--o{ watches : "watches"
    cars ||--o{ watches : "watched by"
    users ||--o{ messages : "sends"
    cars ||--o{ messages : "is about"
    bookings ||--o{ reviews : "reviewed in"
    users ||--o{ reviews : "writes / receives"
    users ||--|{ security_answers : "sets 3"
    users ||--o{ password_reset_tokens : "requests"
    users ||--o| recovery_lockouts : "may have"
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
        TEXT color
        INTEGER seats
        TEXT description
        TEXT created_at
        TEXT updated_at
    }
    car_availability {
        INTEGER id PK
        INTEGER car_id FK
        TEXT start_date
        TEXT end_date
    }
    bookings {
        INTEGER id PK
        INTEGER car_id FK
        INTEGER renter_id FK
        TEXT start_date
        TEXT end_date
        INTEGER total_cents
        TEXT status
        TEXT created_at
        TEXT expires_at
    }
    payments {
        INTEGER id PK
        INTEGER booking_id FK,UK
        INTEGER payer_id FK
        INTEGER payee_id FK
        INTEGER amount_cents
        TEXT created_at
    }
    notifications {
        INTEGER id PK
        INTEGER user_id FK
        TEXT message
        TEXT link
        TEXT created_at
        TEXT read_at
    }
    watches {
        INTEGER id PK
        INTEGER car_id FK
        INTEGER renter_id FK
        INTEGER target_price_cents
        TEXT created_at
    }
    messages {
        INTEGER id PK
        INTEGER car_id FK
        INTEGER sender_id FK
        INTEGER recipient_id FK
        TEXT body
        TEXT created_at
    }
    reviews {
        INTEGER id PK
        INTEGER booking_id FK
        INTEGER reviewer_id FK
        INTEGER reviewee_id FK
        INTEGER rating
        TEXT comment
        TEXT created_at
    }
    security_answers {
        INTEGER user_id PK,FK
        INTEGER position PK
        TEXT question
        TEXT answer_hash
    }
    password_reset_tokens {
        INTEGER id PK
        INTEGER user_id FK
        TEXT token_hash UK
        TEXT created_at
        TEXT expires_at
        TEXT used_at
    }
    recovery_lockouts {
        INTEGER user_id PK,FK
        INTEGER failed_attempts
        TEXT locked_until
    }
```

## users

Everyone with an account. Anyone can rent, and anyone with a listed car is also an owner.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `full_name` | TEXT | |
| `email` | TEXT | Unique, case-insensitive |
| `password_hash` | TEXT | Hashed, never the raw password |
| `balance_cents` | INTEGER | Simulated wallet, in cents, never negative |
| `created_at` | TEXT | UTC |

## cars

One row per listed car.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `owner_id` | INTEGER | → `users.id`, deleted with the owner |
| `model` | TEXT | e.g. "Toyota Camry" |
| `year` | INTEGER | 1950–2100 |
| `mileage` | INTEGER | Never negative |
| `vehicle_type` | TEXT | sedan, suv, truck, coupe, minivan, or convertible |
| `pickup_location` | TEXT | Indexed for search |
| `daily_price_cents` | INTEGER | In cents, above 0 |
| `color` | TEXT | Optional |
| `seats` | INTEGER | Optional, 1–15 |
| `description` | TEXT | Optional |
| `created_at` | TEXT | UTC |
| `updated_at` | TEXT | UTC |

## car_availability

Date ranges when an owner's car can be rented.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `car_id` | INTEGER | → `cars.id`, deleted with the car |
| `start_date` | TEXT | `YYYY-MM-DD` |
| `end_date` | TEXT | `YYYY-MM-DD`, exclusive, after `start_date` |

## bookings

Renters' requests for a car. Triggers refuse two pending/confirmed bookings with overlapping dates on the same car.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `car_id` | INTEGER | → `cars.id` |
| `renter_id` | INTEGER | → `users.id` |
| `start_date` | TEXT | `YYYY-MM-DD` |
| `end_date` | TEXT | `YYYY-MM-DD`, exclusive, after `start_date` |
| `total_cents` | INTEGER | Days × daily price when requested |
| `status` | TEXT | `pending`, `confirmed`, `declined`, or `expired` |
| `created_at` | TEXT | UTC |
| `expires_at` | TEXT | UTC. A pending request expires after this (24 hours) |

## payments

One row per paid booking, recorded when the renter pays through the payment proxy.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `booking_id` | INTEGER | → `bookings.id`. Unique, so a booking can only be paid once |
| `payer_id` | INTEGER | → `users.id` (the renter) |
| `payee_id` | INTEGER | → `users.id` (the owner) |
| `amount_cents` | INTEGER | Above 0 |
| `created_at` | TEXT | UTC |

## notifications

In-app notifications shown on the notifications page.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `user_id` | INTEGER | → `users.id` |
| `message` | TEXT | |
| `link` | TEXT | Optional page to open |
| `created_at` | TEXT | UTC |
| `read_at` | TEXT | UTC. NULL until seen |

## watches

Renters watching a car. Each row becomes an observer of that car.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `car_id` | INTEGER | → `cars.id`. Unique together with `renter_id` |
| `renter_id` | INTEGER | → `users.id` |
| `target_price_cents` | INTEGER | Optional. NULL means any price drop |
| `created_at` | TEXT | UTC |

## messages

Owner–renter messages about a car, allowed before any booking exists.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `car_id` | INTEGER | → `cars.id` |
| `sender_id` | INTEGER | → `users.id` |
| `recipient_id` | INTEGER | → `users.id`, can't be the sender |
| `body` | TEXT | 1–2000 characters |
| `created_at` | TEXT | UTC |

## reviews

Two-way reviews after a finished trip: the renter reviews the owner and the owner reviews the renter.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `booking_id` | INTEGER | → `bookings.id`. Unique together with `reviewer_id` |
| `reviewer_id` | INTEGER | → `users.id` |
| `reviewee_id` | INTEGER | → `users.id`, can't be the reviewer |
| `rating` | INTEGER | 1–5 |
| `comment` | TEXT | Optional, up to 1000 characters |
| `created_at` | TEXT | UTC |

## security_answers

The 3 security questions each user picks at sign-up, checked by the password-recovery chain.

| Column | Type | Notes |
|---|---|---|
| `user_id` | INTEGER | → `users.id`. Primary key together with `position` |
| `position` | INTEGER | 1, 2, or 3 |
| `question` | TEXT | From the fixed question list. Unique per user |
| `answer_hash` | TEXT | Hashed after lowercasing and trimming |

## password_reset_tokens

Single-use, short-lived tokens issued when all 3 answers are right.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `user_id` | INTEGER | → `users.id` |
| `token_hash` | TEXT | SHA-256 of the token. Unique |
| `created_at` | TEXT | UTC |
| `expires_at` | TEXT | UTC, 15 minutes after creation |
| `used_at` | TEXT | UTC. NULL until used |

## recovery_lockouts

Wrong-answer counter that locks password recovery for an account after too many misses.

| Column | Type | Notes |
|---|---|---|
| `user_id` | INTEGER | Primary key, → `users.id` |
| `failed_attempts` | INTEGER | Resets on success or when the lock starts |
| `locked_until` | TEXT | UTC. NULL when not locked |
