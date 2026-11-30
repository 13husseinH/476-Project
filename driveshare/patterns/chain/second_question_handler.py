"""Middle link in the recovery chain: answer #2."""

from .recovery_handler import RecoveryHandler


# "ConcreteHandler" (2 of 3)
class SecondQuestionHandler(RecoveryHandler):
    """Just checks question 2. By this point handler 1 has already found the
    user and confirmed they aren't locked, so this one can stay simple."""

    QUESTION_POSITION = 2

    def handle_request(self, request):
        """Answer 2 right? Then on to handler 3."""
        # guard in case someone wires the chain up in the wrong order. Without
        # a user from handler 1 there's nothing to check the answer against.
        if request.user is None:
            return self._fail(request, "unknown_email")

        if not self._answer_matches(request, self.QUESTION_POSITION):
            return self._fail(request, "wrong_answer")
        return self._pass_to_successor(request)
