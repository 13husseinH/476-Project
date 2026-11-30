"""Chain of Responsibility: the abstract Handler for password recovery.

Same structure as the professor's PurchaseHandler:
  - protected successor          -> self._successor
  - SetSuccessor(successor)      -> set_successor(successor)
  - abstract HandleRequest(...)  -> @abstractmethod handle_request(request)

One difference worth explaining in the presentation: in his example the
*first* handler that can deal with the request handles it and the chain
stops. Here the request has to get through *every* handler. Each one checks
its own question and either stops the request (wrong answer) or hands it on.
It's the same pattern, used as a series of checkpoints instead of a series
of possible approvers.
"""

from abc import ABC, abstractmethod

from ...models import user as user_model
from ...security_questions import check_answer


# "Handler"
class RecoveryHandler(ABC):
    """Base class for the three recovery steps. Knows who's next, and not much else."""

    def __init__(self):
        # starts unlinked, and the client connects the handlers afterwards.
        # The underscore is our "protected", like `protected PurchaseHandler
        # successor` in the slides. Python won't enforce it, but it tells
        # everyone to keep out unless they're a subclass.
        self._successor = None

    def set_successor(self, successor):
        """Link the next handler. The client calls this to build the chain."""
        self._successor = successor

    @abstractmethod
    def handle_request(self, request):
        """Check this step, then either stop the request or pass it on. Returns the request."""

    # ---- helpers the concrete handlers share ------------------------------

    def _pass_to_successor(self, request):
        """Record that this step passed and hand the request on."""
        request.passed.append(type(self).__name__)
        if self._successor is not None:
            return self._successor.handle_request(request)
        # end of the chain. If the last handler didn't approve the request,
        # nobody did, so it stays unapproved.
        return request

    def _fail(self, request, reason):
        """Stop the request here and note who stopped it and why."""
        request.failure = reason
        request.failed_at = type(self).__name__
        return request

    def _answer_matches(self, request, position):
        """Check the answer for one question position against the stored hash."""
        stored = user_model.get_answer_hash(request.user["id"], position)
        given = request.answers.get(position, "")
        # a missing row means the account is broken somehow. Treat it as a
        # wrong answer instead of letting it slip through.
        return stored is not None and check_answer(stored, given)
