"""Friendly error pages instead of a bare 500.

HTML requests get a styled page, and anything under /api/ gets JSON, so the
fetch() calls in our JS can show a message instead of choking on HTML.
"""

from flask import current_app, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

# what we show people, keyed by status code. Anything missing gets the generic one.
FRIENDLY_MESSAGES = {
    400: "Something about that request didn't look right. Check the form and try again.",
    403: "You don't have access to that.",
    404: "We couldn't find that page. It may have been moved or deleted.",
    405: "That action isn't allowed here.",
    500: "Something went wrong on our end. It's been logged, so please try again in a moment.",
}


def _wants_json():
    """API routes and fetch() calls asking for JSON get JSON errors instead of a page."""
    return request.path.startswith("/api/") or (
        request.accept_mimetypes.best == "application/json"
    )


def _respond(status, title):
    """Build the error response, as a page or JSON depending on who asked."""
    message = FRIENDLY_MESSAGES.get(status)
    if message is None:
        # unlisted 4xx is still the client's problem, not a server crash
        message = "We couldn't complete that request." if status < 500 else FRIENDLY_MESSAGES[500]
    if _wants_json():
        return jsonify(error=message, status=status), status
    try:
        return render_template("errors/error.html", status=status, title=title, message=message), status
    except Exception:
        # if the template itself is what's broken we still don't want a bare
        # stack trace, so fall back to a tiny hand-written page
        return f"<h1>{status}</h1><p>{message}</p>", status


def handle_http_error(err):
    """404s, 405s, abort(403) and so on: expected errors, so no logging."""
    return _respond(err.code or 500, err.name)


def handle_unexpected_error(err):
    """Anything we didn't see coming. Log the full traceback, show a calm page."""
    # HTTPExceptions also land here if something re-raises them, so send them
    # back to the right handler instead of turning a 404 into a 500
    if isinstance(err, HTTPException):
        return handle_http_error(err)

    current_app.logger.exception("Unhandled error on %s %s", request.method, request.path)
    return _respond(500, "Server Error")


def register(app):
    # the more specific HTTPException handler wins for 404s and friends.
    # Everything else falls through to the catch-all.
    app.register_error_handler(HTTPException, handle_http_error)
    app.register_error_handler(Exception, handle_unexpected_error)
