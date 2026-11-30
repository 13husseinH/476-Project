"""Small parsers for form input. Each one returns None when the input is bad, and the caller picks the error message."""

from datetime import date
from decimal import Decimal, InvalidOperation


def parse_dollars(text):
    """'45' or '45.50' -> 4500 / 4550 cents. Must be more than $0.

    Decimal instead of float, because float('0.29') * 100 is 28.999... and
    we'd lose a cent.
    """
    try:
        amount = Decimal((text or "").strip().lstrip("$"))
    except InvalidOperation:
        return None
    if amount <= 0 or amount != amount.quantize(Decimal("0.01")):
        return None  # zero, negative, or more than 2 decimal places
    return int(amount * 100)


def parse_date(text):
    """'2026-12-01' -> date. That's the format <input type="date"> sends."""
    try:
        return date.fromisoformat((text or "").strip())
    except ValueError:
        return None


def parse_int(text, low, high):
    """Whole number in [low, high], or None."""
    try:
        value = int((text or "").strip())
    except ValueError:
        return None
    return value if low <= value <= high else None
