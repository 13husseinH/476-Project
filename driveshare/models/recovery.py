"""SQL for password recovery: the lockout counter and the reset tokens.

The chain handlers and the recovery controller call into here, so none of
them have to write SQL themselves.
"""

import hashlib
import secrets
from datetime import timedelta

from werkzeug.security import generate_password_hash

from ..db import get_db
from ..timeutil import parse_utc_string, to_utc_string, utc_now

# 5 wrong tries and recovery is locked for 15 minutes. That's enough slack for
# someone who really forgot, but it makes guessing 3 answers impractical.
MAX_FAILED_ATTEMPTS = 5
LOCK_DURATION = timedelta(minutes=15)

# short-lived on purpose, since the link is basically a password
TOKEN_LIFETIME = timedelta(minutes=15)


# ---- lockouts ---------------------------------------------------------------


def locked_until(user_id):
    """When the recovery lock lifts, as an aware datetime. None if not locked right now."""
    row = get_db().execute(
        "SELECT locked_until FROM recovery_lockouts WHERE user_id = ?", (user_id,)
    ).fetchone()
    if row is None or row["locked_until"] is None:
        return None
    until = parse_utc_string(row["locked_until"])
    # an old lock that already ran out just counts as unlocked. No cleanup job
    # needed: the next failure or success overwrites the row anyway.
    return until if until > utc_now() else None


def record_failure(user_id):
    """Count one wrong attempt, and lock the account once it hits the limit."""
    db = get_db()
    with db:
        # upsert, because most users won't have a row until their first mistake
        db.execute(
            "INSERT INTO recovery_lockouts (user_id, failed_attempts) VALUES (?, 1)"
            " ON CONFLICT(user_id) DO UPDATE SET failed_attempts = failed_attempts + 1",
            (user_id,),
        )
        count = db.execute(
            "SELECT failed_attempts FROM recovery_lockouts WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
        if count >= MAX_FAILED_ATTEMPTS:
            # reset the counter when we lock, so they get a fresh 5 tries
            # after the lock runs out instead of locking again on the next miss
            db.execute(
                "UPDATE recovery_lockouts SET failed_attempts = 0, locked_until = ? WHERE user_id = ?",
                (to_utc_string(utc_now() + LOCK_DURATION), user_id),
            )


def clear_failures(user_id):
    """Wipe the counter after a successful recovery."""
    db = get_db()
    with db:
        db.execute("DELETE FROM recovery_lockouts WHERE user_id = ?", (user_id,))


# ---- reset tokens -------------------------------------------------------------


def _hash_token(raw_token):
    """Fingerprint of a reset token. That's what we store and look up by."""
    # plain SHA-256 is fine here, unlike passwords. The token is 32 random
    # bytes, so there's nothing to brute-force, and slow hashing would only slow us down.
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_reset_token(user_id):
    """Make a new single-use token and return the raw value (the only time it exists unhashed)."""
    raw = secrets.token_urlsafe(32)
    now = utc_now()
    db = get_db()
    with db:
        # any older unused links for this user die here, so only the newest one works
        db.execute(
            "UPDATE password_reset_tokens SET used_at = ? WHERE user_id = ? AND used_at IS NULL",
            (to_utc_string(now), user_id),
        )
        db.execute(
            "INSERT INTO password_reset_tokens (user_id, token_hash, created_at, expires_at)"
            " VALUES (?, ?, ?, ?)",
            (user_id, _hash_token(raw), to_utc_string(now), to_utc_string(now + TOKEN_LIFETIME)),
        )
    return raw


def find_valid_token(raw_token):
    """The token row if it's unused and not expired, otherwise None."""
    return get_db().execute(
        "SELECT * FROM password_reset_tokens"
        " WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?",
        # comparing UTC strings works because the format is fixed width, so
        # alphabetical order is the same as time order
        (_hash_token(raw_token), to_utc_string(utc_now())),
    ).fetchone()


def reset_password_with_token(raw_token, new_password):
    """Use up the token and set the new password in one go. Returns the user id, or None.

    The token gets claimed with a single UPDATE ... WHERE used_at IS NULL. If
    two requests show up with the same link at the same time, only one of
    them can flip used_at, so the other one gets rowcount 0 and fails.
    """
    now = to_utc_string(utc_now())
    token_hash = _hash_token(raw_token)
    db = get_db()
    with db:
        claimed = db.execute(
            "UPDATE password_reset_tokens SET used_at = ?"
            " WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?",
            (now, token_hash, now),
        )
        if claimed.rowcount != 1:
            return None
        user_id = db.execute(
            "SELECT user_id FROM password_reset_tokens WHERE token_hash = ?", (token_hash,)
        ).fetchone()["user_id"]
        db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (generate_password_hash(new_password), user_id),
        )
        db.execute("DELETE FROM recovery_lockouts WHERE user_id = ?", (user_id,))
    return user_id


def attempts_left(user_id):
    """How many wrong tries are left before the lock kicks in, so the page can warn people."""
    row = get_db().execute(
        "SELECT failed_attempts FROM recovery_lockouts WHERE user_id = ?", (user_id,)
    ).fetchone()
    used = row["failed_attempts"] if row else 0
    return MAX_FAILED_ATTEMPTS - used
