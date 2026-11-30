"""Shared fixtures. Every test gets its own throwaway SQLite file."""

import pytest

from driveshare import create_app
from driveshare.db import get_db, reset_database


@pytest.fixture
def make_app(tmp_path):
    """Factory, for tests that need to add a route before the first request."""

    def _make(seed=True):
        app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
        with app.app_context():
            reset_database(seed=seed)
        return app

    return _make


@pytest.fixture
def app(make_app):
    return make_app()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    """A connection inside an app context, for tests that poke the DB directly."""
    with app.app_context():
        yield get_db()
