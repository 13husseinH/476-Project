"""Public landing page."""

from flask import Blueprint, render_template

from ..models import car

bp = Blueprint("home", __name__)


@bp.route("/")
def index():
    """Landing page with the newest listings."""
    # public page, so it must not touch `session` (that would hand every
    # visitor a cookie). Login state gets added in feature/auth-singleton.
    return render_template("home.html", cars=car.list_newest())
