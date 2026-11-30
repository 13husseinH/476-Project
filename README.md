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

## Status

Repo setup only. Setup and run instructions (Windows and Mac) land with `feature/project-skeleton`.

## Docs

- [Class diagrams](docs/class-diagrams.md)
- [Database schema](docs/db-schema.md)
- [Screenshots](docs/screenshots/)

## Workflow

- `main` is always demo-ready and only changes through pull requests.
- Start each feature branch from the latest `main` when you begin working on it.
- Update `docs/` in the same PR that changes the code.
- `git config commit.template .gitmessage` adds the team co-author lines to commits made in the editor.
