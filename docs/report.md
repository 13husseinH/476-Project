# DriveShare

## Class Diagrams

### Singleton

```mermaid
classDiagram
    class SessionManager {
        <<Singleton>>
        -_instance : SessionManager$
        -_instance_lock : Lock$
        -_construction_key : object$
        -_sessions : dict~str, UserSession~
        -_lock : Lock
        +idle_timeout : timedelta
        -SessionManager(key)
        +get_instance() SessionManager$
        +create_session(user_id) UserSession
        +get_session(token) UserSession
        +end_session(token) void
        +end_all_sessions_for(user_id) void
        +active_count() int
        +clear() void
        -_purge_expired(now) void
    }
    class UserSession {
        +token : str
        +user_id : int
        +created_at : datetime
        +last_seen : datetime
        +csrf_token : str
    }
    class auth_session {
        <<client>>
        +load_logged_in_user() void
        +log_in(user_id) void
        +log_out() void
    }
    SessionManager --> SessionManager : _instance
    SessionManager "1" o-- "*" UserSession : _sessions
    auth_session ..> SessionManager : get_instance()
```

`SessionManager` keeps every logged-in session on the server, and `get_instance()` is the only way to get it: the constructor is private and the instance is created lazily under a lock. There can only be one, because it *is* the list of who's logged in.

### Chain of Responsibility

```mermaid
classDiagram
    class RecoveryHandler {
        <<abstract>>
        #_successor : RecoveryHandler
        +set_successor(successor) void
        +handle_request(request) RecoveryRequest*
        #_pass_to_successor(request) RecoveryRequest
        #_fail(request, reason) RecoveryRequest
        #_answer_matches(request, position) bool
    }
    class FirstQuestionHandler {
        +QUESTION_POSITION : int$
        +handle_request(request) RecoveryRequest
    }
    class SecondQuestionHandler {
        +QUESTION_POSITION : int$
        +handle_request(request) RecoveryRequest
    }
    class ThirdQuestionHandler {
        +QUESTION_POSITION : int$
        +handle_request(request) RecoveryRequest
    }
    class RecoveryRequest {
        +email : str
        +answers : dict
        +user : User
        +approved : bool
        +reset_token : str
        +failure : str
        +failed_at : str
        +locked_until : datetime
        +passed : list
    }
    class password_recovery {
        <<client>>
        +build_chain() RecoveryHandler
        +attempt_recovery(email, answers) RecoveryRequest
    }
    RecoveryHandler <|-- FirstQuestionHandler
    RecoveryHandler <|-- SecondQuestionHandler
    RecoveryHandler <|-- ThirdQuestionHandler
    RecoveryHandler --> RecoveryHandler : _successor
    RecoveryHandler ..> RecoveryRequest : handles
    password_recovery ..> FirstQuestionHandler : builds chain 1 → 2 → 3
```

Password recovery passes a `RecoveryRequest` down three separate handlers, one per security question, and any wrong answer stops it. Handler 1 also checks that the account exists and isn't locked, and handler 3 approves the request and issues the single-use reset token.

### Builder

```mermaid
classDiagram
    class ListingDirector {
        +construct(builder : ListingBuilder) void
    }
    class ListingBuilder {
        <<abstract>>
        +build_details()* void
        +build_location()* void
        +build_price()* void
        +build_availability()* void
        +build_extras()* void
        +get_result()* CarListing
    }
    class FormListingBuilder {
        -_form : dict
        -_listing : CarListing
        +errors : dict
        -_text(name : str) str
        +build_details() void
        +build_location() void
        +build_price() void
        +build_availability() void
        +build_extras() void
        +get_result() CarListing
    }
    class SeedListingBuilder {
        -_spec : dict
        -_listing : CarListing
        +build_details() void
        +build_location() void
        +build_price() void
        +build_availability() void
        +build_extras() void
        +get_result() CarListing
    }
    class CarListing {
        +owner_id : int
        +model : str
        +year : int
        +mileage : int
        +vehicle_type : str
        +pickup_location : str
        +daily_price_cents : int
        +color : str
        +seats : int
        +description : str
        +availability : list
        +add_availability(start, end) void
    }
    ListingDirector o-- ListingBuilder : uses
    ListingBuilder <|-- FormListingBuilder
    ListingBuilder <|-- SeedListingBuilder
    FormListingBuilder ..> CarListing : builds
    SeedListingBuilder ..> CarListing : builds
```

`ListingDirector` runs the same build steps in the same order on any `ListingBuilder`. `FormListingBuilder` builds a `CarListing` from the owner's form, and `SeedListingBuilder` builds the demo cars. The optional parts (color, seats, description) are only filled in when they're provided.

### Mediator

```mermaid
classDiagram
    class SearchMediator {
        <<interface>>
        +register(component : UIComponent) void
        +notify(sender : UIComponent, event : str, data) void
    }
    class SearchPageMediator {
        -components : dict
        +register(component : UIComponent) void
        +notify(sender : UIComponent, event : str, data) void
        +runSearch() void
        +showError(message : str) void
    }
    class UIComponent {
        <<abstract>>
        #mediator : SearchMediator
        #name : str
        +send(event : str, data) void
        +receive(event : str, data)* void
    }
    class SearchForm {
        +getCriteria() object
        +receive(event : str, data) void
    }
    class FilterPanel {
        +getFilters() object
        +receive(event : str, data) void
    }
    class ResultsList {
        +receive(event : str, data) void
        +render(cars : list) void
    }
    class StatusBar {
        +receive(event : str, data) void
    }
    SearchMediator <|.. SearchPageMediator
    UIComponent <|-- SearchForm
    UIComponent <|-- FilterPanel
    UIComponent <|-- ResultsList
    UIComponent <|-- StatusBar
    UIComponent --> SearchMediator : mediator
    SearchPageMediator --> "4" UIComponent : components
```

The search page's components never talk to each other directly. Each one sends events to `SearchPageMediator`, which runs the search and tells the results list, status bar, and form what to do next.

### Proxy

```mermaid
classDiagram
    class PaymentService {
        <<interface>>
        +pay(booking_id : int)* int
    }
    class RealPaymentService {
        +pay(booking_id : int) int
    }
    class PaymentProxy {
        -_user : User
        -_real : RealPaymentService
        +PaymentProxy(user : User)
        +pay(booking_id : int) int
        -_check_access(booking_id : int) void
    }
    class PaymentError {
        <<exception>>
    }
    PaymentService <|.. RealPaymentService
    PaymentService <|.. PaymentProxy
    PaymentProxy --> RealPaymentService : _real (created lazily)
    PaymentProxy ..> PaymentError : raises
    RealPaymentService ..> PaymentError : raises
```

The "Pay $X" button only talks to `PaymentProxy`, which checks that the user is logged in, is the renter on a confirmed and unpaid booking, and has enough balance. Only then does it create `RealPaymentService` and pass the call through, which moves the money and notifies both sides.

### Observer

```mermaid
classDiagram
    class Subject {
        <<interface>>
        +register_observer(observer : Observer)* void
        +remove_observer(observer : Observer)* void
        +notify_observers()* void
    }
    class Observer {
        <<interface>>
        +update(subject : Subject)* void
    }
    class WatchedCar {
        +car_id : int
        +title : str
        +daily_price_cents : int
        +previous_price_cents : int
        +last_change : str
        -_observers : list~Observer~
        +load(car_id : int)$ WatchedCar
        +register_observer(observer : Observer) void
        +remove_observer(observer : Observer) void
        +notify_observers() void
        +set_price(new_price_cents : int) void
        +add_availability(start, end) void
        +availability_opened() void
    }
    class RenterWatcher {
        +renter_id : int
        +target_price_cents : int
        +update(subject : Subject) void
        -_price_hit_target(subject) bool
    }
    Subject <|.. WatchedCar
    Observer <|.. RenterWatcher
    WatchedCar o-- "*" Observer : _observers
```

`WatchedCar` is the subject: changing a car's price or opening up dates goes through it, and it calls `update()` on every `RenterWatcher` loaded from the watches table. Each watcher decides whether its renter cares (a price drop to their target, or new availability) and sends them a notification.

## Database Schema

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

### users

Everyone with an account. Anyone can rent, and anyone with a listed car is also an owner.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `full_name` | TEXT | |
| `email` | TEXT | Unique, case-insensitive |
| `password_hash` | TEXT | Hashed, never the raw password |
| `balance_cents` | INTEGER | Simulated wallet, in cents, never negative |
| `created_at` | TEXT | UTC |

### cars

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

### car_availability

Date ranges when an owner's car can be rented.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `car_id` | INTEGER | → `cars.id`, deleted with the car |
| `start_date` | TEXT | `YYYY-MM-DD` |
| `end_date` | TEXT | `YYYY-MM-DD`, exclusive, after `start_date` |

### bookings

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

### payments

One row per paid booking, recorded when the renter pays through the payment proxy.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `booking_id` | INTEGER | → `bookings.id`. Unique, so a booking can only be paid once |
| `payer_id` | INTEGER | → `users.id` (the renter) |
| `payee_id` | INTEGER | → `users.id` (the owner) |
| `amount_cents` | INTEGER | Above 0 |
| `created_at` | TEXT | UTC |

### notifications

In-app notifications shown on the notifications page.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `user_id` | INTEGER | → `users.id` |
| `message` | TEXT | |
| `link` | TEXT | Optional page to open |
| `created_at` | TEXT | UTC |
| `read_at` | TEXT | UTC. NULL until seen |

### watches

Renters watching a car. Each row becomes an observer of that car.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `car_id` | INTEGER | → `cars.id`. Unique together with `renter_id` |
| `renter_id` | INTEGER | → `users.id` |
| `target_price_cents` | INTEGER | Optional. NULL means any price drop |
| `created_at` | TEXT | UTC |

### messages

Owner–renter messages about a car, allowed before any booking exists.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `car_id` | INTEGER | → `cars.id` |
| `sender_id` | INTEGER | → `users.id` |
| `recipient_id` | INTEGER | → `users.id`, can't be the sender |
| `body` | TEXT | 1–2000 characters |
| `created_at` | TEXT | UTC |

### reviews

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

### security_answers

The 3 security questions each user picks at sign-up, checked by the password-recovery chain.

| Column | Type | Notes |
|---|---|---|
| `user_id` | INTEGER | → `users.id`. Primary key together with `position` |
| `position` | INTEGER | 1, 2, or 3 |
| `question` | TEXT | From the fixed question list. Unique per user |
| `answer_hash` | TEXT | Hashed after lowercasing and trimming |

### password_reset_tokens

Single-use, short-lived tokens issued when all 3 answers are right.

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER | Primary key |
| `user_id` | INTEGER | → `users.id` |
| `token_hash` | TEXT | SHA-256 of the token. Unique |
| `created_at` | TEXT | UTC |
| `expires_at` | TEXT | UTC, 15 minutes after creation |
| `used_at` | TEXT | UTC. NULL until used |

### recovery_lockouts

Wrong-answer counter that locks password recovery for an account after too many misses.

| Column | Type | Notes |
|---|---|---|
| `user_id` | INTEGER | Primary key, → `users.id` |
| `failed_attempts` | INTEGER | Resets on success or when the lock starts |
| `locked_until` | TEXT | UTC. NULL when not locked |

## Screenshots

![Home page with the newest listings.](screenshots/home.png)
Home page with the newest listings.

![Search with filters; the components are coordinated by the Mediator.](screenshots/search.png)
Search with filters; the components are coordinated by the Mediator.

![Car page for a renter: details, reviews, booking and watch forms.](screenshots/car-detail.png)
Car page for a renter: details, reviews, booking and watch forms.

![Sign-up with three security questions.](screenshots/register.png)
Sign-up with three security questions.

![Login page.](screenshots/login.png)
Login page.

![Password recovery, step 1: enter email.](screenshots/forgot-password.png)
Password recovery, step 1: enter email.

![Password recovery, step 2: answers go through the Chain of Responsibility.](screenshots/recovery-questions.png)
Password recovery, step 2: answers go through the Chain of Responsibility.

![Password recovery, step 3: set a new password with the reset token.](screenshots/reset-password.png)
Password recovery, step 3: set a new password with the reset token.

![Account page with reviews received and chosen security questions.](screenshots/account.png)
Account page with reviews received and chosen security questions.

![Owner lists a car (built with the Builder).](screenshots/list-car.png)
Owner lists a car (built with the Builder).

![Owner's listed cars.](screenshots/my-cars.png)
Owner's listed cars.

![Owner updates price and availability.](screenshots/edit-car.png)
Owner updates price and availability.

![Owner's booking requests with confirm/decline.](screenshots/bookings-owner.png)
Owner's booking requests with confirm/decline.

![Renter's trips with the Pay button (Proxy).](screenshots/bookings-renter.png)
Renter's trips with the Pay button (Proxy).

![Renter's watchlist (Observer).](screenshots/watchlist.png)
Renter's watchlist (Observer).

![In-app notifications.](screenshots/notifications.png)
In-app notifications.

![Message inbox.](screenshots/messages.png)
Message inbox.

![Owner–renter conversation.](screenshots/message-thread.png)
Owner–renter conversation.

![Rental history.](screenshots/history.png)
Rental history.

![Leaving a review after a trip.](screenshots/review.png)
Leaving a review after a trip.

![Friendly error page.](screenshots/error-404.png)
Friendly error page.
