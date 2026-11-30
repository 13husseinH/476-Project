# DriveShare – Class Diagrams

**Team:** Hussein, Mohammad Hider Ahmad, Mohamed Alhmood

Mermaid class diagrams for each design pattern and the main app structure.
Each diagram is updated in the same PR that changes the code it describes.
We use the same UML notation as the course slides: `+` public, `-` private, `#` protected, `<<interface>>` / `<<abstract>>`.

## App structure (MVC)

The professor's architecture lecture asks for MVC, so the folders follow it directly:

- **Model**: `driveshare/models/`, where all the SQL lives
- **View**: `driveshare/views/`, the Jinja templates
- **Controller**: `driveshare/controllers/`, one Flask blueprint per feature

```mermaid
flowchart LR
    Browser -->|HTTP request| Controller["controllers/*.py<br/>(Flask blueprints)"]
    Controller -->|query / update| Model["models/*.py"]
    Model -->|SQL| DB[("SQLite<br/>instance/driveshare.db")]
    Controller -->|render with data| View["views/*.html<br/>(Jinja templates)"]
    View -->|HTML| Browser
    Errors["errors.py<br/>friendly 4xx/5xx"] -.->|catches anything that escapes| Controller
```

## Design patterns

| Pattern | Owner | Status |
|---|---|---|
| Singleton (session manager) | Hussein | Done, see below |
| Chain of Responsibility (password recovery) | Hussein | Planned: `feature/password-recovery-chain` |
| Builder (car listings) | Mohamed Alhmood | Planned: `feature/listing-builder` |
| Mediator (UI components) | Mohammad Hider Ahmad | Planned: `feature/search-ui-mediator` |
| Proxy (payment) | Mohammad Hider Ahmad | Planned: `feature/payment-proxy` |
| Observer (watched cars) | Mohamed Alhmood | Planned: `feature/watchlist-observer` |

Each pattern gets its own section here with a class diagram when its branch lands.

## Singleton: `SessionManager`

**Owner:** Hussein · **Code:** [`driveshare/patterns/singleton/session_manager.py`](../driveshare/patterns/singleton/session_manager.py)

One `SessionManager` holds every logged-in session on the server. It has to be a single
instance because it *is* the record of who's logged in. With two of them, you could log in
through one and look logged out to code asking the other.

```mermaid
classDiagram
    class SessionManager {
        <<Singleton>>
        -_instance$ : SessionManager
        -_instance_lock$ : Lock
        -_construction_key$ : object
        -_sessions : dict~str, UserSession~
        -_lock : Lock
        +idle_timeout : timedelta
        -SessionManager(key)
        +get_instance()$ SessionManager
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
        <<module>>
        +load_logged_in_user() void
        +log_in(user_id) void
        +log_out() void
        +login_required(view)
        +check_csrf() void
    }
    SessionManager --> SessionManager : _instance
    SessionManager "1" o-- "*" UserSession : _sessions
    auth_session ..> SessionManager : get_instance()
```

`$` marks static members (underlined in standard UML). `-` is private, `+` is public.

**How it maps to the slides** (`Lecture Singleton & Factory`, the thread-safe Singleton example):

| Slide (Java/C#) | Ours (Python) |
|---|---|
| `private static Singleton instance;` | `_instance = None` class attribute |
| `private Singleton() {}` | `__init__` raises unless it gets the private `_construction_key` (Python has no private constructors) |
| `public static Singleton getInstance()` | `@classmethod get_instance()` |
| `if (instance == null) instance = new Singleton();` (lazy initialization) | Same check. The instance is only built on the first call. |
| `synchronized` | `_instance_lock` with double-checked locking, since Flask serves requests on several threads |
| `MainApp` calls `Singleton.getInstance()` | `auth_session.py` calls `SessionManager.get_instance()` on every request |

**Login flow:**

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as auth controller
    participant A as auth_session
    participant S as SessionManager
    B->>C: POST /login (email, password)
    C->>C: check password hash
    C->>A: log_in(user_id)
    A->>S: get_instance().create_session(user_id)
    S-->>A: UserSession (random token)
    A-->>B: cookie with the token only
    Note over B,S: on every later request
    B->>A: request + cookie
    A->>S: get_instance().get_session(token)
    S-->>A: UserSession, or None if expired
```

**Design notes:**
- Sessions live in the Singleton's memory, so restarting the server logs everyone out. That's fine for this project.
- Only `log_in()` creates a session. Anonymous visitors never get a cookie.
- Each session expires after 2 hours idle and carries its own CSRF token.
