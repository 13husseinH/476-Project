"""The SessionManager Singleton on its own, without Flask in the way."""

import threading
from datetime import timedelta

import pytest

from driveshare.patterns.singleton import SessionManager


def test_get_instance_always_returns_the_same_object():
    assert SessionManager.get_instance() is SessionManager.get_instance()


def test_constructor_is_off_limits():
    # the Python version of "constructor is private, cannot use new"
    with pytest.raises(RuntimeError):
        SessionManager()


def test_same_instance_across_threads():
    # this is the race the lock prevents. Throw away the instance first so
    # all the threads race to build a brand new one.
    original = SessionManager._instance
    SessionManager._instance = None
    try:
        seen = []
        start = threading.Barrier(16)

        # each thread asks for the instance at the same moment
        def grab():
            start.wait()  # line all the threads up so they really do hit get_instance together
            seen.append(SessionManager.get_instance())

        threads = [threading.Thread(target=grab) for _ in range(16)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len({id(m) for m in seen}) == 1
    finally:
        SessionManager._instance = original


def test_create_get_end_session():
    manager = SessionManager.get_instance()
    s = manager.create_session(user_id=42)
    assert manager.get_session(s.token).user_id == 42
    manager.end_session(s.token)
    assert manager.get_session(s.token) is None


def test_tokens_are_unique_per_login():
    manager = SessionManager.get_instance()
    a = manager.create_session(1)
    b = manager.create_session(1)
    assert a.token != b.token
    assert a.csrf_token != b.csrf_token


def test_idle_sessions_expire():
    manager = SessionManager.get_instance()
    s = manager.create_session(7)
    # rather than actually waiting 2 hours, push last_seen into the past
    s.last_seen -= manager.idle_timeout + timedelta(seconds=1)
    assert manager.get_session(s.token) is None
    assert manager.active_count() == 0


def test_end_all_sessions_for_user():
    manager = SessionManager.get_instance()
    manager.create_session(5)
    manager.create_session(5)
    keep = manager.create_session(6)
    manager.end_all_sessions_for(5)
    assert manager.active_count() == 1
    assert manager.get_session(keep.token) is not None


def test_unknown_or_empty_token_is_none():
    manager = SessionManager.get_instance()
    assert manager.get_session("nope") is None
    assert manager.get_session(None) is None
