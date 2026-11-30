"""The security question list and answer handling.

Shared with feature/password-recovery-chain, where each handler checks one answer.
"""

import re

from werkzeug.security import check_password_hash, generate_password_hash

# users pick 3 different questions from this list at registration. A fixed list
# (instead of free text) keeps people from writing questions like "what's 1+1"
QUESTIONS = [
    "What was the name of your first pet?",
    "What city were you born in?",
    "What was the make of your first car?",
    "What is your mother's maiden name?",
    "What was the name of your elementary school?",
    "What was your childhood nickname?",
    "What street did you grow up on?",
]


def normalize_answer(answer):
    """'  Fluffy  the Cat ' and 'fluffy the cat' should both count as correct."""
    return re.sub(r"\s+", " ", answer).strip().lower()


def hash_answer(answer):
    """Normalize, then hash, the same way we treat a password. These answers are basically backup passwords."""
    return generate_password_hash(normalize_answer(answer))


def check_answer(answer_hash, answer):
    """Normalize the guess the same way, or "Buddy" wouldn't match "buddy"."""
    return check_password_hash(answer_hash, normalize_answer(answer))
