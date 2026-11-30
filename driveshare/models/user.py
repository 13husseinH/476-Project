"""User accounts: creating them, finding them, checking passwords."""

import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db
from ..security_questions import hash_answer
from ..timeutil import now_string


class EmailTakenError(Exception):
    """Raised when signup hits an email that's already registered, so the form can say so nicely."""


def create_user(full_name, email, password, security_qa, balance_cents=0):
    """Insert a user plus their 3 security answers, all or nothing.

    `security_qa` is a list of (question, answer) pairs in order 1-3.
    """
    db = get_db()
    try:
        # `with db` makes this one transaction. If an answer insert fails we
        # don't want a user left behind with only some of their questions.
        with db:
            cur = db.execute(
                "INSERT INTO users (full_name, email, password_hash, balance_cents, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (full_name.strip(), email.strip(), generate_password_hash(password), balance_cents, now_string()),
            )
            user_id = cur.lastrowid
            for position, (question, answer) in enumerate(security_qa, start=1):
                db.execute(
                    "INSERT INTO security_answers (user_id, position, question, answer_hash)"
                    " VALUES (?, ?, ?, ?)",
                    (user_id, position, question, hash_answer(answer)),
                )
    except sqlite3.IntegrityError as err:
        # the UNIQUE email constraint is the real guard. Checking first and
        # then inserting could race with a second signup using the same email.
        if "users.email" in str(err):
            raise EmailTakenError(email) from err
        raise
    return user_id


def get_by_id(user_id):
    """The full user row, or None. Used on every request to load whoever's logged in."""
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def get_by_email(email):
    """Lookup for login and password recovery."""
    # the column is COLLATE NOCASE, so this matches regardless of case
    return get_db().execute("SELECT * FROM users WHERE email = ?", (email.strip(),)).fetchone()


def authenticate(email, password):
    """Return the user if the email/password pair is right, otherwise None."""
    user = get_by_email(email)
    if user is None:
        return None
    return user if check_password_hash(user["password_hash"], password) else None


def get_security_questions(user_id):
    """Just the question text, in position order (never the answer hashes)."""
    rows = get_db().execute(
        "SELECT position, question FROM security_answers WHERE user_id = ? ORDER BY position",
        (user_id,),
    ).fetchall()
    return [(r["position"], r["question"]) for r in rows]


def get_answer_hash(user_id, position):
    """Hashed answer for one question (1-3). Each recovery handler fetches only its own."""
    row = get_db().execute(
        "SELECT answer_hash FROM security_answers WHERE user_id = ? AND position = ?",
        (user_id, position),
    ).fetchone()
    return row["answer_hash"] if row else None
