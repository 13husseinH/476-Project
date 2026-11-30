"""SQLite connection handling plus the reset-db CLI command."""

import os
import sqlite3

import click
from flask import current_app, g


def get_db():
    """One connection per request, reused until the request ends."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def connect(path):
    """Open a connection with the settings every part of the app expects."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row  # lets us do row["email"] instead of row[2]
    # SQLite ships with foreign keys OFF. Without this, ON DELETE CASCADE
    # and the REFERENCES checks just get ignored.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def close_db(_error=None):
    """Runs at the end of every request, even after an error, so connections don't pile up."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_schema(conn):
    """Drop and recreate every table from schema.sql."""
    with current_app.open_resource("schema.sql") as f:
        conn.executescript(f.read().decode("utf-8"))


def reset_database(seed=True, activity=True):
    """Wipe the DB and rebuild it, optionally loading the demo data.

    activity=False loads just the users and cars. Tests use that, so they
    start from cars with no bookings, messages, etc.
    """
    from .seed import seed_activity, seed_database

    conn = get_db()
    init_schema(conn)
    if seed:
        seed_database(conn)
        if activity:
            seed_activity(conn)
    conn.commit()


def ensure_database(app):
    """Create and seed the DB on first run so `python run.py` just works."""
    if os.path.exists(app.config["DATABASE"]):
        return
    with app.app_context():
        reset_database(seed=True)
    print(f"Created a fresh demo database at {app.config['DATABASE']}")


@click.command("reset-db")
@click.option("--no-seed", is_flag=True, help="Leave the tables empty.")
def reset_db_command(no_seed):
    """Wipe the database and rebuild it (with demo data unless --no-seed)."""
    reset_database(seed=not no_seed)
    click.echo("Database reset" + ("." if no_seed else " and demo data loaded."))


def init_app(app):
    """Register the cleanup hook and the reset-db command with the app."""
    app.teardown_appcontext(close_db)
    app.cli.add_command(reset_db_command)
