"""The notifications page."""

from flask import Blueprint, g, render_template

from ..auth_session import login_required
from ..models import notification

bp = Blueprint("notifications", __name__)


@bp.route("/notifications")
@login_required
def list_notifications():
    items = notification.list_for_user(g.user["id"])
    # opening the page counts as reading them. Render first so the new
    # ones can still be highlighted this one time.
    page = render_template("notifications/list.html", items=items)
    notification.mark_all_read(g.user["id"])
    return page
