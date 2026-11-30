# Class Diagrams

## Singleton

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

## Chain of Responsibility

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

## Builder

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

## Mediator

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

## Proxy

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

## Observer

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
