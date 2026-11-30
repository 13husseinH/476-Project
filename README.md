# DriveShare

A peer-to-peer car rental platform (think Turo) built for **CIS 476 – Software Architecture and Design Patterns**.
Owners list their cars, renters search and book them, and both sides can message, pay, and review each other.

## Team

| Name | GitHub |
|---|---|
| Hussein | [@13husseinH](https://github.com/13husseinH) |
| Mohammad Hider Ahmad | [@Mhider24](https://github.com/Mhider24) |
| Mohamed Alhmood | [@MohamedAlhmood](https://github.com/MohamedAlhmood) |

## Design pattern owners

Each of us presents the patterns we own.

| Pattern | Where it's used | Branch | Owner |
|---|---|---|---|
| Singleton | User session manager | `feature/auth-singleton` | Hussein |
| Chain of Responsibility | Password recovery (one handler per security question) | `feature/password-recovery-chain` | Hussein |
| Builder | Building car listings with optional attributes | `feature/listing-builder` | Mohamed Alhmood |
| Observer | Notifying renters about watched cars | `feature/watchlist-observer` | Mohamed Alhmood |
| Mediator | Coordinating UI components on the page | `feature/search-ui-mediator` | Mohammad Hider Ahmad |
| Proxy | Secure access to the (simulated) payment system | `feature/payment-proxy` | Mohammad Hider Ahmad |

## Getting started

You need **Python 3.10 or newer** (check with `python --version`, or `python3 --version` on Mac).

**Windows (PowerShell)**

```powershell
git clone https://github.com/13husseinH/476-Project.git
cd 476-Project
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

> If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

**Mac (Terminal)**

```bash
git clone https://github.com/13husseinH/476-Project.git
cd 476-Project
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Then open **http://127.0.0.1:5050**. The first run creates `instance/driveshare.db` and loads the demo data.
(We use port 5050 because macOS keeps 5000 busy for AirPlay. Set `DRIVESHARE_PORT` to change it.)

### Useful commands

Run these from the project folder with the virtual environment activated. They're the same on Windows and Mac.

| What | Command |
|---|---|
| Run the app | `python run.py` |
| Wipe the DB and reload demo data | `python -m flask --app driveshare reset-db` |
| Wipe the DB, leave it empty | `python -m flask --app driveshare reset-db --no-seed` |
| Run the tests | `python -m pytest` |

Run `reset-db` whenever you pull a branch that changed `schema.sql`.

Turning on debug mode: `$env:DRIVESHARE_DEBUG="1"` (PowerShell) or `export DRIVESHARE_DEBUG=1` (Mac).
Leave it off for demos, because the debugger replaces our friendly error pages.

### Demo accounts

Every demo account uses the password **`DriveShare123!`**.

| Name | Email | Role in the demo |
|---|---|---|
| Ava Thompson | `ava.owner@example.com` | Owner (2 cars, Dearborn) |
| Marcus Lee | `marcus.owner@example.com` | Owner (3 cars, Detroit) |
| Priya Patel | `priya.owner@example.com` | Owner (2 cars, Ann Arbor) |
| Jordan Rivera | `jordan.renter@example.com` | Renter |
| Sam Nguyen | `sam.renter@example.com` | Renter |
| Leah Kim | `leah.renter@example.com` | Renter |

Logging in arrives with `feature/auth-singleton`. The demo data lives in `driveshare/seed.py` and grows as features land.

## Project layout

```
run.py                  start the app (python run.py)
driveshare/
  __init__.py           create_app(): wires everything together
  config.py             settings (secrets come from env vars)
  db.py                 SQLite connection + reset-db command
  schema.sql            all tables
  seed.py               demo data
  timeutil.py           UTC helpers: every timestamp goes through these
  errors.py             friendly error pages / JSON errors
  models/               M: SQL queries
  views/                V: Jinja templates
  controllers/          C: Flask blueprints
  patterns/             design pattern classes, one file per role (added per feature)
  static/               CSS and JS
tests/                  pytest suite
docs/                   class diagrams, DB schema, screenshots
```

## Ground rules in the code

- **UTC everywhere.** The DB only accepts `YYYY-MM-DDTHH:MM:SSZ`. Use `timeutil.now_string()` and never `datetime.now()`. The browser shows local time.
- **Money in cents.** Store and calculate integer cents, and format with the `money` template filter.
- **No session for anonymous visitors.** Public pages must not write to `session`, so bots never get a cookie.
- **Friendly errors.** Unexpected exceptions are logged and show a styled 500 page (JSON for `/api/...`).

## Docs

- [Class diagrams](docs/class-diagrams.md)
- [Database schema](docs/db-schema.md)
- [Screenshots](docs/screenshots/)

| Home | Error page |
|---|---|
| ![Home page](docs/screenshots/home.png) | ![404 page](docs/screenshots/error-404.png) |

## Workflow

- `main` is always demo-ready and only changes through pull requests.
- Start each feature branch from the latest `main` when you begin working on it.
- Update `docs/` in the same PR that changes the code.
- `git config commit.template .gitmessage` adds the team co-author lines to commits made in the editor.
