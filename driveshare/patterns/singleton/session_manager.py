"""Singleton pattern: the one SessionManager for the whole server.

Same shape as the professor's thread-safe Singleton:
  - private static instance   -> SessionManager._instance
  - private constructor       -> __init__ refuses to run without a private key
  - static getInstance()      -> SessionManager.get_instance(), lazy init
  - `synchronized`            -> a threading.Lock around creation
"""

import secrets
import threading
from dataclasses import dataclass, field
from datetime import timedelta

from ...timeutil import utc_now

# how long a session survives with no activity. Kept here instead of in
# Flask config so the Singleton doesn't depend on any particular app object.
DEFAULT_IDLE_TIMEOUT = timedelta(hours=2)


@dataclass
class UserSession:
    """What the manager remembers about one logged-in browser."""

    token: str
    user_id: int
    created_at: object  # aware UTC datetime
    last_seen: object  # bumped on every request, drives the idle timeout
    # per-session CSRF token. Lives here (server side) instead of in a
    # cookie, so anonymous visitors never need one.
    csrf_token: str = field(default_factory=lambda: secrets.token_urlsafe(32))


# "Singleton"
class SessionManager:
    """Keeps track of every logged-in session on the server.

    It has to be a Singleton because it *is* the list of who's logged in. If
    two of these existed, a user could log in through one and then look
    logged out to code that happened to ask the other.
    """

    # private static instance, None until somebody first asks for it (lazy init)
    _instance = None

    # Python's stand-in for Java's `synchronized`. The Flask dev server handles
    # requests on multiple threads, so two first requests could race here.
    _instance_lock = threading.Lock()

    # Python has no private constructors. Instead get_instance() passes this
    # secret object in, and __init__ refuses to run without it.
    _construction_key = object()

    def __init__(self, key=None):
        # the 'private constructor'. Only get_instance() knows the key, so
        # SessionManager() from anywhere else blows up on purpose.
        if key is not SessionManager._construction_key:
            raise RuntimeError("SessionManager is a Singleton, use SessionManager.get_instance()")
        self._sessions = {}  # token -> UserSession
        # separate lock for the dict itself, since logins/logouts can happen
        # on different threads at the same time
        self._lock = threading.Lock()
        self.idle_timeout = DEFAULT_IDLE_TIMEOUT

    @classmethod
    def get_instance(cls):
        """The only way to get the SessionManager. Creates it on first call."""
        # double-checked locking: the outer check skips the lock on every call
        # after the first, and the inner one stops two threads that both got
        # past the outer check from each building their own instance
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = cls(cls._construction_key)
        return cls._instance

    # ---- session operations ------------------------------------------------

    def create_session(self, user_id):
        """Start a session for a user who just proved who they are.

        Only called from login/registration. Nobody gets a session just for
        visiting a page.
        """
        now = utc_now()
        session = UserSession(
            token=secrets.token_urlsafe(32), user_id=user_id, created_at=now, last_seen=now
        )
        with self._lock:
            self._purge_expired(now)  # cheap housekeeping while we hold the lock anyway
            self._sessions[session.token] = session
        return session

    def get_session(self, token):
        """Look up a live session and bump its last_seen. Returns None if missing or expired."""
        if not token:
            return None
        now = utc_now()
        with self._lock:
            session = self._sessions.get(token)
            if session is None:
                return None
            if now - session.last_seen > self.idle_timeout:
                del self._sessions[token]
                return None
            session.last_seen = now
            return session

    def end_session(self, token):
        """Log out. Safe to call with a token that's already gone."""
        with self._lock:
            self._sessions.pop(token, None)

    def end_all_sessions_for(self, user_id):
        """Kick a user out everywhere, e.g. after a password reset."""
        with self._lock:
            for token in [t for t, s in self._sessions.items() if s.user_id == user_id]:
                del self._sessions[token]

    def active_count(self):
        """How many people are logged in right now. Mostly for tests."""
        with self._lock:
            return len(self._sessions)

    def clear(self):
        """Drop every session. Tests use this so they don't leak into each other."""
        with self._lock:
            self._sessions.clear()

    def _purge_expired(self, now):
        # caller must already hold self._lock
        stale = [t for t, s in self._sessions.items() if now - s.last_seen > self.idle_timeout]
        for token in stale:
            del self._sessions[token]
