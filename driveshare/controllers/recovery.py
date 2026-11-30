"""Forgot-password pages: email -> 3 questions -> new password.

Heads up: none of this touches `session`. Whoever's resetting a password is
logged out by definition, and we don't hand out sessions to anonymous
visitors. So the email gets carried between steps in a hidden form field,
and the reset step is authorized by the token in the URL.
"""

from flask import Blueprint, g, make_response, redirect, render_template, request, url_for

from ..auth_session import log_out
from ..controllers.auth import MIN_PASSWORD_LENGTH
from ..models import recovery as recovery_model
from ..models import user as user_model
from ..password_recovery import attempt_recovery
from ..patterns.singleton import SessionManager
from ..timeutil import to_utc_string

bp = Blueprint("recovery", __name__)

# deliberately vague. Saying *which* answer was wrong would let someone crack
# them one at a time.
WRONG_ANSWERS_MSG = "One or more answers didn't match."
UNKNOWN_EMAIL_MSG = "We couldn't find an account with that email."


def _email_page(error=None, locked_until=None, email=""):
    """Render step 1 (the email form), with an error or lock notice if there is one."""
    # locked_until goes to the template as a UTC string, and the local_time
    # filter shows it in the viewer's own timezone
    return render_template(
        "recovery/email.html",
        error=error,
        locked_until=to_utc_string(locked_until) if locked_until else None,
        email=email,
    )


def _questions_page(user, email, error=None, attempts_left=None):
    """Render step 2 with this user's 3 questions. Never pre-fills old answers."""
    return render_template(
        "recovery/questions.html",
        questions=user_model.get_security_questions(user["id"]),
        email=email,
        error=error,
        attempts_left=attempts_left,
    )


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Step 1: which account? Shows that account's questions if it can be recovered right now."""
    if request.method == "GET":
        return _email_page()

    email = request.form.get("email", "").strip()
    user = user_model.get_by_email(email) if email else None
    if user is None:
        return _email_page(error=UNKNOWN_EMAIL_MSG, email=email)

    # check the lock up front too, so people don't type 3 answers only to be
    # told it's locked. The chain still checks again, since this page isn't the real guard.
    until = recovery_model.locked_until(user["id"])
    if until:
        return _email_page(locked_until=until, email=email)

    return _questions_page(user, email)


@bp.route("/forgot-password/answers", methods=["POST"])
def check_answers():
    """Step 2: send the answers through the chain of responsibility."""
    email = request.form.get("email", "")
    answers = {i: request.form.get(f"answer_{i}", "") for i in (1, 2, 3)}
    result = attempt_recovery(email, answers)

    if result.approved:
        return redirect(url_for("recovery.reset_password", token=result.reset_token))

    if result.failure == "unknown_email":
        return _email_page(error=UNKNOWN_EMAIL_MSG, email=email)

    if result.failure == "locked":
        return _email_page(locked_until=result.locked_until, email=email)

    # wrong answer. That failure might have been the one that triggered the lock.
    until = recovery_model.locked_until(result.user["id"])
    if until:
        return _email_page(locked_until=until, email=email)
    return _questions_page(
        result.user, email, error=WRONG_ANSWERS_MSG, attempts_left=recovery_model.attempts_left(result.user["id"])
    )


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    """Step 3: pick a new password. The token in the URL is the only proof the user passed the questions."""
    errors = {}

    if request.method == "POST":
        password = request.form.get("password", "")
        if len(password) < MIN_PASSWORD_LENGTH:
            errors["password"] = f"Use at least {MIN_PASSWORD_LENGTH} characters."
        elif password != request.form.get("confirm_password", ""):
            errors["confirm_password"] = "Passwords don't match."
        else:
            user_id = recovery_model.reset_password_with_token(token, password)
            if user_id is not None:
                # whoever knew the old password could still be logged in
                # somewhere, so log the account out everywhere
                SessionManager.get_instance().end_all_sessions_for(user_id)
                if g.user and g.user["id"] == user_id:
                    log_out()  # also drop this browser's now-dead cookie
                return redirect(url_for("auth.login", reset="1"))
            # token got used or expired while they were typing. Fall through to the invalid page.

    valid = recovery_model.find_valid_token(token) is not None
    response = make_response(
        render_template("recovery/reset.html", token=token, valid=valid, errors=errors),
        200 if valid else 400,
    )
    # the token is in the URL, so don't let the browser leak it to other
    # sites through the Referer header if someone clicks a link on this page
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
