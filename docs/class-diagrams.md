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
| Singleton (session manager) | Hussein | Planned: `feature/auth-singleton` |
| Chain of Responsibility (password recovery) | Hussein | Planned: `feature/password-recovery-chain` |
| Builder (car listings) | Mohamed Alhmood | Planned: `feature/listing-builder` |
| Mediator (UI components) | Mohammad Hider Ahmad | Planned: `feature/search-ui-mediator` |
| Proxy (payment) | Mohammad Hider Ahmad | Planned: `feature/payment-proxy` |
| Observer (watched cars) | Mohamed Alhmood | Planned: `feature/watchlist-observer` |

Each pattern gets its own section here with a class diagram when its branch lands.
