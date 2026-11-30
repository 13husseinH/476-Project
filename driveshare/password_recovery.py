"""The client side of the recovery chain. It builds the chain and sends requests into it.

This is the `Main()` from the professor's CoR example, where he creates
ProgramManager, DistrictManager, and COO, then calls SetSuccessor to link them.
"""

from .models import recovery as recovery_model
from .patterns.chain import (
    FirstQuestionHandler,
    RecoveryRequest,
    SecondQuestionHandler,
    ThirdQuestionHandler,
)


def build_chain():
    """Wire up handler 1 -> 2 -> 3 and return the head of the chain.

    The handlers don't know about each other. The order lives here and only
    here, so adding or reordering a step means changing this function, not the handlers.
    """
    first = FirstQuestionHandler()
    second = SecondQuestionHandler()
    third = ThirdQuestionHandler()
    first.set_successor(second)
    second.set_successor(third)
    return first


def attempt_recovery(email, answers):
    """Run one recovery attempt through the chain and keep score of failures.

    `answers` is {1: ..., 2: ..., 3: ...}. Returns the finished RecoveryRequest.
    """
    request = RecoveryRequest(email=email.strip(), answers=answers)
    result = build_chain().handle_request(request)

    # only wrong answers count toward the lock. An unknown email has no
    # account to lock, and a locked attempt never got to check any answers.
    if result.failure == "wrong_answer":
        recovery_model.record_failure(result.user["id"])
    elif result.approved:
        recovery_model.clear_failures(result.user["id"])
    return result
