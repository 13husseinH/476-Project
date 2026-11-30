"""Last link in the recovery chain: answer #3, then hand out the reset token."""

from ...models import recovery as recovery_model
from .recovery_handler import RecoveryHandler


# "ConcreteHandler" (3 of 3)
class ThirdQuestionHandler(RecoveryHandler):
    """Checks question 3. If the request made it this far, all three answers
    are right, so this is the only handler allowed to approve it and issue a token."""

    QUESTION_POSITION = 3

    def handle_request(self, request):
        """Answer 3 right? Then approve the request and mint a reset token."""
        if request.user is None:
            return self._fail(request, "unknown_email")

        if not self._answer_matches(request, self.QUESTION_POSITION):
            return self._fail(request, "wrong_answer")

        request.approved = True
        request.reset_token = recovery_model.create_reset_token(request.user["id"])
        # normally there's no successor after this one, but passing it on
        # anyway means we could bolt on another step later (an email code, say)
        # without touching this class
        return self._pass_to_successor(request)
