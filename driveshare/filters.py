"""Jinja filters used across the views."""

from markupsafe import Markup, escape


def money(cents):
    """2500 -> '$25.00'. Money stays as integer cents everywhere else."""
    return f"${cents / 100:,.2f}"


def local_time(utc_string):
    """Wrap a UTC DB timestamp in a <time> tag.

    The raw UTC value is the fallback text. static/js/time.js swaps it for the
    viewer's local time, so the server never has to guess anyone's timezone.
    """
    safe = escape(utc_string)
    return Markup(f'<time datetime="{safe}" data-local-time>{safe}</time>')


def register(app):
    """Make the filters available in every template."""
    app.add_template_filter(money)
    app.add_template_filter(local_time)
