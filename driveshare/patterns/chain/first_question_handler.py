"""First link in the recovery chain: is this a real, unlocked account, and is answer #1 right?"""

from ...models import recovery as recovery_model
from ...models import user as user_model
from .recovery_handler import RecoveryHandler


# "ConcreteHandler" (1 of 3)
class FirstQuestionHandler(RecoveryHandler):
    """Gatekeeper. Finds the account and checks the lock before looking at any answers."""

    QUESTION_POSITION = 1

    def handle_request(self, request):
        """Account exists? Not locked? Answer 1 right? Any no stops the chain here."""
        user = user_model.get_by_email(request.email)
        if user is None:
            return self._fail(request, "unknown_email")

        # check the lock *before* the answer. Otherwise a locked account would
        # still tell an attacker whether their guess was right.
        until = recovery_model.locked_until(user["id"])
        if until is not None:
            request.locked_until = until
            return self._fail(request, "locked")

        # later handlers need the user too, so it rides along on the request
        request.user = user

        if not self._answer_matches(request, self.QUESTION_POSITION):
            return self._fail(request, "wrong_answer")
        return self._pass_to_successor(request)
