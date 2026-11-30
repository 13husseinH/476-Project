"""Register, log in, log out, and the account page."""

import re

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..auth_session import is_safe_next, log_in, log_out, login_required
from ..models import review as review_model
from ..models import user as user_model
from ..security_questions import QUESTIONS

bp = Blueprint("auth", __name__)

MIN_PASSWORD_LENGTH = 8
# deliberately loose. Real validation would be sending a confirmation email.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_registration(form):
    """Returns (errors, cleaned security Q/A list). Empty errors means good to go."""
    errors = {}

    if not form.get("full_name", "").strip():
        errors["full_name"] = "Enter your name."
    if not EMAIL_RE.match(form.get("email", "").strip()):
        errors["email"] = "Enter a valid email address."

    password = form.get("password", "")
    if len(password) < MIN_PASSWORD_LENGTH:
        errors["password"] = f"Use at least {MIN_PASSWORD_LENGTH} characters."
    elif password != form.get("confirm_password", ""):
        errors["confirm_password"] = "Passwords don't match."

    qa = []
    for i in (1, 2, 3):
        question = form.get(f"question_{i}", "")
        answer = form.get(f"answer_{i}", "")
        if question not in QUESTIONS:
            errors[f"question_{i}"] = "Pick a question."
        elif not answer.strip():
            errors[f"answer_{i}"] = "Enter an answer."
        qa.append((question, answer))

    picked = [q for q, _ in qa if q]
    if len(set(picked)) < len(picked):
        errors["questions"] = "Pick three different questions."

    return errors, qa


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Sign-up form. On success it creates the account and logs them straight in."""
    if g.user:
        return redirect(url_for("auth.account"))

    errors = {}
    if request.method == "POST":
        errors, qa = _validate_registration(request.form)
        if not errors:
            try:
                user_id = user_model.create_user(
                    request.form["full_name"], request.form["email"], request.form["password"], qa
                )
            except user_model.EmailTakenError:
                errors["email"] = "There's already an account with that email."
            else:
                log_in(user_id)
                flash("Welcome to DriveShare! Your account is ready.")
                return redirect(url_for("auth.account"))

    # passwords and answers are never echoed back into the form
    return render_template("auth/register.html", questions=QUESTIONS, errors=errors, form=request.form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Email + password. Sends them back to whatever page sent them here (if it's ours)."""
    next_url = request.values.get("next", "")
    if g.user:
        return redirect(next_url if is_safe_next(next_url) else url_for("auth.account"))

    error = None
    if request.method == "POST":
        user = user_model.authenticate(request.form.get("email", ""), request.form.get("password", ""))
        if user is None:
            # same message either way, so the form can't be used to check
            # which emails have accounts
            error = "Email or password is incorrect."
        else:
            log_in(user["id"])
            return redirect(next_url if is_safe_next(next_url) else url_for("auth.account"))

    # set by the reset-password page. A query param instead of flash(), because
    # flash() would write to the session and give this anonymous visitor a cookie.
    notice = "Password updated. Log in with your new password." if request.args.get("reset") == "1" else None
    return render_template(
        "auth/login.html", error=error, notice=notice, email=request.form.get("email", ""), next_url=next_url
    )


@bp.route("/logout", methods=["POST"])
def logout():
    """Kill the session and head home."""
    # POST only: a GET logout could be triggered by any <img> tag on another site
    log_out()
    return redirect(url_for("home.index"))


@bp.route("/account")
@login_required
def account():
    """Your own profile: name, balance, and which security questions you picked."""
    questions = user_model.get_security_questions(g.user["id"])
    reviews = review_model.about_user(g.user["id"])
    return render_template(
        "account.html", questions=questions, reviews=reviews, avg_rating=review_model.average(reviews)
    )
