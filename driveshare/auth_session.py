"""Glue between Flask requests and the SessionManager Singleton.

In the professor's example this is the `MainApp` part: it never calls the
constructor, it always goes through SessionManager.get_instance().

The browser cookie only holds a random token. Who that token belongs to is
something only the SessionManager knows.
"""

import functools
import secrets

from flask import abort, g, redirect, request, session, url_for

from .models import user as user_model
from .patterns.singleton import SessionManager

# key inside Flask's signed cookie where we keep the token
SESSION_KEY = "sid"


def load_logged_in_user():
    """Runs before every request. Sets g.user (or None) for views and templates."""
    g.user = None
    g.user_session = None

    # just reading the session doesn't create a cookie, so anonymous visitors stay cookie-free
    token = session.get(SESSION_KEY)
    if token is None:
        return

    user_session = SessionManager.get_instance().get_session(token)
    user = user_model.get_by_id(user_session.user_id) if user_session else None
    if user is None:
        # expired, server restarted, or the account got deleted. Drop the
        # dead cookie so we don't look it up again on every request.
        if user_session:
            SessionManager.get_instance().end_session(token)
        session.clear()
        return

    g.user = user
    g.user_session = user_session


def log_in(user_id):
    """Start a fresh session for this user. The only place a session cookie gets created."""
    manager = SessionManager.get_instance()
    old_token = session.get(SESSION_KEY)
    if old_token:
        manager.end_session(old_token)
    # new token on every login, so a token someone planted in the browser
    # beforehand (session fixation) is useless after you log in
    session.clear()
    user_session = manager.create_session(user_id)
    session[SESSION_KEY] = user_session.token
    g.user = user_model.get_by_id(user_id)
    g.user_session = user_session


def log_out():
    """End this browser's session on the server and drop its cookie."""
    token = session.get(SESSION_KEY)
    if token:
        SessionManager.get_instance().end_session(token)
        session.clear()  # Flask deletes the cookie once the session is empty
    g.user = None
    g.user_session = None


def login_required(view):
    """Decorator for pages that need a logged-in user. Sends others to login, then back."""

    # functools.wraps keeps the view's real name, which Flask needs for url_for
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped


def is_safe_next(target):
    """Only follow ?next= to pages on our own site. Otherwise it's an open redirect."""
    return bool(target) and target.startswith("/") and not target.startswith("//") and "\\" not in target


def check_csrf():
    """Runs before every request. Blocks forged form posts from other sites.

    Two layers:
      - if the browser sends an Origin header, it has to be us
      - logged-in users must also send the per-session token stored in
        their UserSession (forms include it as a hidden field)
    Anonymous forms (login/register) skip the token, because handing out a
    token would mean giving every visitor a session. SameSite=Lax plus the
    Origin check covers those.
    """
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return

    origin = request.headers.get("Origin")
    if origin and origin != request.host_url.rstrip("/"):
        abort(400)

    if g.get("user_session") is not None:
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
        # compare_digest so the check takes the same time however many characters match
        if not secrets.compare_digest(sent, g.user_session.csrf_token):
            abort(400)


def csrf_token():
    """Template helper: {{ csrf_token() }} in every POST form."""
    user_session = g.get("user_session")
    return user_session.csrf_token if user_session else ""


def init_app(app):
    """Hook the session check and CSRF check into every request."""
    # order matters: we need to know who's logged in before checking their token
    app.before_request(load_logged_in_user)
    app.before_request(check_csrf)
    app.jinja_env.globals["csrf_token"] = csrf_token
