"""Singleton pattern: the server-wide SessionManager lives here."""

from .session_manager import SessionManager, UserSession

__all__ = ["SessionManager", "UserSession"]
