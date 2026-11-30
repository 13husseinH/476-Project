"""The request object that travels down the recovery chain.

In the professor's purchase example the request is just a number (the amount).
Ours needs more, because each handler reads part of it and the handlers that
run later need to see what the earlier ones found (like the user).
"""

from dataclasses import dataclass, field


@dataclass
class RecoveryRequest:
    """Everything the handlers need, plus a spot for them to write down the outcome."""

    email: str
    answers: dict  # {1: "buddy", 2: "...", 3: "..."}, keyed by question position

    # filled in as it moves along the chain
    user: object = None  # set by FirstQuestionHandler once it finds the account
    approved: bool = False  # only ThirdQuestionHandler ever flips this
    reset_token: str = None  # raw token, also from ThirdQuestionHandler

    # when something fails: why, and which handler stopped the request. The UI
    # gives a vague message on purpose, but tests and logs want the details.
    failure: str = None  # "unknown_email" | "locked" | "wrong_answer"
    failed_at: str = None
    locked_until: object = None  # aware datetime, only set when failure == "locked"

    # names of handlers that let it through, handy for tests and for showing the chain in the demo
    passed: list = field(default_factory=list)
