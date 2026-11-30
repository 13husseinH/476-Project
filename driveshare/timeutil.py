"""Time helpers. Every timestamp in DriveShare is UTC.

Rule for the whole team: never call datetime.now() / datetime.utcnow()
directly, go through these helpers. The DB stores UTC strings like
"2026-11-30T21:15:00Z" and the browser converts them to local time for
display (see static/js/time.js). Mixing local and UTC causes off-by-hours
bugs that are a pain to track down.
"""

from datetime import datetime, timezone

# one fixed format so string comparison in SQL sorts correctly
UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def utc_now():
    """Current time as a timezone-aware UTC datetime (seconds precision)."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def to_utc_string(dt):
    """Turn an aware datetime into our DB string format.

    Naive datetimes are rejected on purpose. We can't know what zone they
    were meant to be in, and guessing is exactly the bug we're avoiding.
    """
    if dt.tzinfo is None:
        raise ValueError("naive datetime, attach a timezone first")
    return dt.astimezone(timezone.utc).strftime(UTC_FORMAT)


def parse_utc_string(value):
    """Inverse of to_utc_string. Gives back an aware UTC datetime."""
    return datetime.strptime(value, UTC_FORMAT).replace(tzinfo=timezone.utc)


def now_string():
    """Shortcut for the most common case: 'now' ready to insert into the DB."""
    return to_utc_string(utc_now())


def today_utc():
    """Today's date in UTC. Rental dates are plain dates, and 'today' is always the UTC day."""
    return utc_now().date()
