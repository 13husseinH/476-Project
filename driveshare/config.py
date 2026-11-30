"""App settings. Anything secret comes from environment variables."""

import os


class Config:
    """Default settings. Tests override these through create_app(test_config)."""

    # fine for local dev, but set DRIVESHARE_SECRET_KEY for anything shared
    SECRET_KEY = os.environ.get("DRIVESHARE_SECRET_KEY", "dev-only-change-me")

    # None means "use instance/driveshare.db", which gets filled in by create_app
    DATABASE = os.environ.get("DRIVESHARE_DATABASE")

    # Flask only sends a session cookie once something is actually written to
    # the session, so plain visitors (and bots) never get one. Keep it that
    # way: don't touch `session` on public pages.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
