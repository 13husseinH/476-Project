"""DriveShare app package. `create_app()` is the only entry point.

We use the app-factory setup so tests can spin up a fresh app with its own
throwaway database instead of touching the real one.
"""

import os

from flask import Flask

from . import auth_session, db, errors, filters
from .config import Config


def create_app(test_config=None):
    """Build and configure the Flask app.

    `test_config` overrides anything in Config, which is how the tests point
    the app at a temp database.
    """
    # templates live in views/ instead of Flask's default templates/ so the
    # MVC split (models / views / controllers) is obvious in the folder tree
    app = Flask(__name__, instance_relative_config=True, template_folder="views")
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # the SQLite file goes in instance/ (gitignored) unless something overrides it
    os.makedirs(app.instance_path, exist_ok=True)
    if not app.config.get("DATABASE"):
        app.config["DATABASE"] = os.path.join(app.instance_path, "driveshare.db")

    db.init_app(app)
    filters.register(app)
    errors.register(app)
    auth_session.init_app(app)

    from .controllers import (
        auth, bookings, history, home, listings, messages, notifications, recovery, search, watchlist,
    )

    app.register_blueprint(home.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(recovery.bp)
    app.register_blueprint(listings.bp)
    app.register_blueprint(search.bp)
    app.register_blueprint(bookings.bp)
    app.register_blueprint(notifications.bp)
    app.register_blueprint(watchlist.bp)
    app.register_blueprint(messages.bp)
    app.register_blueprint(history.bp)

    return app
