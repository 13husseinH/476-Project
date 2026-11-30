# DriveShare

A peer-to-peer car rental platform for CIS 476.

## Team

| Name | GitHub |
|---|---|
| Hussein | [@13husseinH](https://github.com/13husseinH) |
| Mohammad Hider Ahmad | [@Mhider24](https://github.com/Mhider24) |
| Mohamed Alhmood | [@MohamedAlhmood](https://github.com/MohamedAlhmood) |

## Design pattern owners

| Pattern | Used for | Owner |
|---|---|---|
| Singleton | User session manager | Hussein |
| Chain of Responsibility | Password recovery | Hussein |
| Builder | Car listings | Mohamed Alhmood |
| Observer | Watched-car notifications | Mohamed Alhmood |
| Mediator | UI components | Mohammad Hider Ahmad |
| Proxy | Payments | Mohammad Hider Ahmad |

## How to run

Needs Python 3.10+.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

**Mac (Terminal)**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

Then open http://127.0.0.1:5050. The database gets created and filled with demo data on the first run.

**Reset the database** (wipes everything and reloads the demo data):

```
python -m flask --app driveshare reset-db
```

## Demo logins

Password for every account: `DriveShare123!`

| Name | Email |
|---|---|
| Ava Thompson (owner) | `ava.owner@example.com` |
| Marcus Lee (owner) | `marcus.owner@example.com` |
| Priya Patel (owner) | `priya.owner@example.com` |
| Jordan Rivera (renter) | `jordan.renter@example.com` |
| Sam Nguyen (renter) | `sam.renter@example.com` |
| Leah Kim (renter) | `leah.renter@example.com` |

Security answers for every account (for "Forgot password?"): first pet `buddy`, city born in `dearborn`, first car `honda`.
