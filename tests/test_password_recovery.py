"""Password recovery: the chain on its own, then the whole flow through the pages."""

import re
from datetime import timedelta

import pytest

from driveshare.models import recovery as recovery_model
from driveshare.password_recovery import attempt_recovery, build_chain
from driveshare.patterns.chain import (
    FirstQuestionHandler,
    RecoveryHandler,
    SecondQuestionHandler,
    ThirdQuestionHandler,
)
from driveshare.patterns.singleton import SessionManager
from driveshare.timeutil import to_utc_string, utc_now

EMAIL = "ava.owner@example.com"
# demo answers from seed.py, deliberately typed with messy case and spacing
GOOD = {1: "  BUDDY ", 2: "Dearborn", 3: "honda"}


@pytest.fixture
def ctx(app):
    """Most chain tests need an app context to reach the DB."""
    with app.app_context():
        yield


def _user_id(db, email=EMAIL):
    """Look up a seeded user's id by email."""
    return db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]


def _token_count(db):
    """How many reset tokens exist, used or not. Proves failed attempts don't mint any."""
    return db.execute("SELECT COUNT(*) FROM password_reset_tokens").fetchone()[0]


# ---- the chain itself ------------------------------------------------------------


def test_chain_is_wired_first_second_third(ctx):
    head = build_chain()
    assert type(head) is FirstQuestionHandler
    assert type(head._successor) is SecondQuestionHandler
    assert type(head._successor._successor) is ThirdQuestionHandler
    assert head._successor._successor._successor is None


def test_three_distinct_handler_classes():
    # not one class reused three times: three separate subclasses of the abstract handler
    classes = {FirstQuestionHandler, SecondQuestionHandler, ThirdQuestionHandler}
    assert len(classes) == 3
    assert all(issubclass(c, RecoveryHandler) for c in classes)


def test_abstract_handler_cant_be_created():
    with pytest.raises(TypeError):
        RecoveryHandler()


def test_all_answers_correct(ctx, db):
    result = attempt_recovery(EMAIL, GOOD)
    assert result.approved
    assert result.failure is None
    assert result.passed == ["FirstQuestionHandler", "SecondQuestionHandler", "ThirdQuestionHandler"]
    assert result.reset_token
    assert _token_count(db) == 1


@pytest.mark.parametrize(
    "position, stopped_by",
    [(1, "FirstQuestionHandler"), (2, "SecondQuestionHandler"), (3, "ThirdQuestionHandler")],
)
def test_each_wrong_answer_stops_at_its_handler(ctx, db, position, stopped_by):
    result = attempt_recovery(EMAIL, {**GOOD, position: "wrong"})
    assert not result.approved
    assert result.failure == "wrong_answer"
    assert result.failed_at == stopped_by
    # handlers after the failing one never ran
    assert len(result.passed) == position - 1
    assert result.reset_token is None
    assert _token_count(db) == 0


def test_unknown_email(ctx):
    result = attempt_recovery("nobody@example.com", GOOD)
    assert result.failure == "unknown_email"
    assert result.failed_at == "FirstQuestionHandler"
    assert result.passed == []


def test_blank_answers_fail(ctx):
    assert attempt_recovery(EMAIL, {1: "", 2: "", 3: ""}).failure == "wrong_answer"


def test_locks_after_too_many_wrong_answers(ctx, db):
    for _ in range(recovery_model.MAX_FAILED_ATTEMPTS):
        attempt_recovery(EMAIL, {**GOOD, 2: "wrong"})

    # now even the right answers get stopped at handler 1
    result = attempt_recovery(EMAIL, GOOD)
    assert result.failure == "locked"
    assert result.failed_at == "FirstQuestionHandler"
    assert result.locked_until > utc_now()
    assert _token_count(db) == 0


def test_lock_wears_off(ctx, db):
    for _ in range(recovery_model.MAX_FAILED_ATTEMPTS):
        attempt_recovery(EMAIL, {**GOOD, 1: "wrong"})
    # pretend the 15 minutes went by
    db.execute(
        "UPDATE recovery_lockouts SET locked_until = ? WHERE user_id = ?",
        (to_utc_string(utc_now() - timedelta(seconds=1)), _user_id(db)),
    )
    db.commit()
    assert attempt_recovery(EMAIL, GOOD).approved


def test_success_resets_the_failure_count(ctx, db):
    attempt_recovery(EMAIL, {**GOOD, 3: "wrong"})
    attempt_recovery(EMAIL, {**GOOD, 3: "wrong"})
    attempt_recovery(EMAIL, GOOD)
    assert recovery_model.attempts_left(_user_id(db)) == recovery_model.MAX_FAILED_ATTEMPTS


def test_lock_is_per_account(ctx):
    for _ in range(recovery_model.MAX_FAILED_ATTEMPTS):
        attempt_recovery(EMAIL, {**GOOD, 1: "wrong"})
    assert attempt_recovery("marcus.owner@example.com", GOOD).approved


def test_new_token_kills_the_old_one(ctx):
    first = attempt_recovery(EMAIL, GOOD).reset_token
    second = attempt_recovery(EMAIL, GOOD).reset_token
    assert recovery_model.find_valid_token(first) is None
    assert recovery_model.find_valid_token(second) is not None


def test_token_is_stored_hashed(ctx, db):
    raw = attempt_recovery(EMAIL, GOOD).reset_token
    stored = db.execute("SELECT token_hash FROM password_reset_tokens").fetchone()["token_hash"]
    assert stored != raw


# ---- through the pages ---------------------------------------------------------------


def _get_reset_url(client):
    """Walk steps 1 and 2 with the right answers. Returns the /reset-password/... path."""
    page = client.post("/forgot-password", data={"email": EMAIL})
    assert "What was the name of your first pet?" in page.get_data(as_text=True)
    res = client.post("/forgot-password/answers", data={"email": EMAIL, "answer_1": "buddy", "answer_2": "dearborn", "answer_3": "honda"})
    assert res.status_code == 302
    location = res.headers["Location"]
    assert "/reset-password/" in location
    return location


# submit the new-password form on a reset link
def _reset(client, url, password="BrandNewPass1"):
    return client.post(url, data={"password": password, "confirm_password": password})


def test_full_recovery_flow(client, login):
    url = _get_reset_url(client)
    page = client.get(url)
    assert page.status_code == 200
    assert page.headers["Referrer-Policy"] == "no-referrer"

    res = _reset(client, url)
    assert res.status_code == 302
    assert "reset=1" in res.headers["Location"]
    assert "Password updated" in client.get(res.headers["Location"]).get_data(as_text=True)

    # old password is dead, new one works
    assert login(email=EMAIL).status_code == 200
    assert login(email=EMAIL, password="BrandNewPass1").status_code == 302


def test_recovery_never_creates_a_session(client):
    # the whole flow is for logged-out people, so it shouldn't hand out cookies
    responses = [
        client.get("/forgot-password"),
        client.post("/forgot-password", data={"email": EMAIL}),
        client.post("/forgot-password/answers", data={"email": EMAIL, "answer_1": "x", "answer_2": "x", "answer_3": "x"}),
    ]
    assert all("Set-Cookie" not in r.headers for r in responses)


def test_unknown_email_page(client):
    res = client.post("/forgot-password", data={"email": "nobody@example.com"})
    assert "couldn" in res.get_data(as_text=True)  # "couldn't find an account" with an escaped apostrophe


def test_wrong_answers_page_is_vague_and_counts_down(client):
    res = client.post("/forgot-password/answers", data={"email": EMAIL, "answer_1": "buddy", "answer_2": "nope", "answer_3": "honda"})
    html = res.get_data(as_text=True)
    assert "One or more answers" in html
    assert "4 tries left" in html
    assert "question 2" not in html.lower()  # don't say which one was wrong


def test_locked_account_page(client):
    for _ in range(recovery_model.MAX_FAILED_ATTEMPTS):
        res = client.post("/forgot-password/answers", data={"email": EMAIL, "answer_1": "nope", "answer_2": "x", "answer_3": "x"})
    assert "locked until" in res.get_data(as_text=True)
    # and step 1 refuses up front now
    assert "locked until" in client.post("/forgot-password", data={"email": EMAIL}).get_data(as_text=True)


def test_expired_token(client, db, login):
    url = _get_reset_url(client)
    db.execute("UPDATE password_reset_tokens SET expires_at = ?", (to_utc_string(utc_now() - timedelta(minutes=1)),))
    db.commit()

    assert client.get(url).status_code == 400
    res = _reset(client, url)
    assert res.status_code == 400
    assert "work anymore" in res.get_data(as_text=True)
    assert login(email=EMAIL, password="BrandNewPass1").status_code == 200  # password didn't change


def test_token_cant_be_reused(client, login):
    url = _get_reset_url(client)
    assert _reset(client, url, "FirstNewPass1").status_code == 302
    second = _reset(client, url, "SecondNewPass2")
    assert second.status_code == 400
    # check the rejected one first: after a successful login this client would
    # need a CSRF token to post to /login again
    assert login(email=EMAIL, password="SecondNewPass2").status_code == 200
    assert login(email=EMAIL, password="FirstNewPass1").status_code == 302


def test_made_up_token(client):
    assert client.get("/reset-password/not-a-real-token").status_code == 400


def test_reset_validation(client):
    url = _get_reset_url(client)
    assert "at least 8" in client.post(url, data={"password": "short", "confirm_password": "short"}).get_data(as_text=True)
    assert "match" in client.post(url, data={"password": "LongEnough1", "confirm_password": "Different1"}).get_data(as_text=True)
    # a failed form submit doesn't burn the token
    assert client.get(url).status_code == 200


def test_reset_logs_out_other_sessions(app, client):
    # someone's logged in as Ava on another browser...
    other = app.test_client()
    other.post("/login", data={"email": EMAIL, "password": "DriveShare123!"})
    assert other.get("/account").status_code == 200

    # ...then Ava resets her password here, so the other browser gets kicked out
    _reset(client, _get_reset_url(client))
    assert other.get("/account").status_code == 302
    assert SessionManager.get_instance().active_count() == 0


def test_login_page_links_to_recovery(client):
    assert "/forgot-password" in client.get("/login").get_data(as_text=True)
