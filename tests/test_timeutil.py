"""UTC helpers. If these drift, every timestamp in the app does too."""

from datetime import datetime, timedelta, timezone

import pytest

from driveshare import timeutil


def test_utc_now_is_aware_and_utc():
    now = timeutil.utc_now()
    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)


def test_round_trip():
    dt = datetime(2026, 11, 30, 21, 15, 0, tzinfo=timezone.utc)
    s = timeutil.to_utc_string(dt)
    assert s == "2026-11-30T21:15:00Z"
    assert timeutil.parse_utc_string(s) == dt


def test_other_zones_get_converted_to_utc():
    # 4pm in Detroit (EST, UTC-5) is 9pm UTC
    est = timezone(timedelta(hours=-5))
    dt = datetime(2026, 11, 30, 16, 0, 0, tzinfo=est)
    assert timeutil.to_utc_string(dt) == "2026-11-30T21:00:00Z"


def test_naive_datetimes_are_rejected():
    with pytest.raises(ValueError):
        timeutil.to_utc_string(datetime(2026, 11, 30, 12, 0, 0))


def test_now_string_matches_db_format():
    s = timeutil.now_string()
    assert s.endswith("Z")
    timeutil.parse_utc_string(s)  # would raise if the format drifted
