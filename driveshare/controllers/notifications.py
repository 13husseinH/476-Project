"""The notifications page."""

from flask import Blueprint, g, render_template

from ..auth_session import login_required
from ..models import notification

bp = Blueprint("notifications", __name__)


@bp.app_context_processor
def unread_badge():
    """Makes `unread_count` available in every template, for the number next to Notifications in the nav."""
    user = g.get("user")
    return {"unread_count": notification.unread_count(user["id"]) if user else 0}


@bp.route("/notifications")
@login_required
def list_notifications():
    items = notification.list_for_user(g.user["id"])
    # opening the page counts as reading them. Render first so the new
    # ones can still be highlighted this one time.
    page = render_template("notifications/list.html", items=items)
    notification.mark_all_read(g.user["id"])
    return page
