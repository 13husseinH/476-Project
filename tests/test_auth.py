"""Register / login / logout through the real routes."""

import re

from driveshare.patterns.singleton import SessionManager
from driveshare.security_questions import QUESTIONS, check_answer


def _registration(**overrides):
    """A valid sign-up form. Tests override just the field they want to break."""
    data = {
        "full_name": "Test Renter",
        "email": "new.renter@example.com",
        "password": "longenough1",
        "confirm_password": "longenough1",
        "question_1": QUESTIONS[0],
        "answer_1": "  Fluffy ",
        "question_2": QUESTIONS[1],
        "answer_2": "Detroit",
        "question_3": QUESTIONS[2],
        "answer_3": "Ford",
    }
    data.update(overrides)
    return data


def _csrf(html):
    """Pull the CSRF token out of a rendered page, like the browser would submit it."""
    return re.search(r'name="csrf_token" value="([^"]*)"', html).group(1)


# ---- register ----------------------------------------------------------------


def test_register_creates_user_and_logs_in(client, db):
    res = client.post("/register", data=_registration())
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/account")
    assert "Set-Cookie" in res.headers  # the session starts here, at signup

    user = db.execute("SELECT * FROM users WHERE email = 'new.renter@example.com'").fetchone()
    assert user is not None
    assert user["password_hash"] != "longenough1"
    assert user["created_at"].endswith("Z")  # UTC like everything else

    page = client.get("/account").get_data(as_text=True)
    assert "Test Renter" in page


def test_security_answers_are_hashed_and_normalized(client, db):
    client.post("/register", data=_registration())
    rows = db.execute(
        "SELECT sa.* FROM security_answers sa JOIN users u ON u.id = sa.user_id"
        " WHERE u.email = 'new.renter@example.com' ORDER BY position"
    ).fetchall()
    assert [r["question"] for r in rows] == QUESTIONS[:3]
    assert "fluffy" not in rows[0]["answer_hash"].lower()
    # stored as "  Fluffy ", so any casing/spacing of fluffy should match
    assert check_answer(rows[0]["answer_hash"], "FLUFFY")
    assert check_answer(rows[0]["answer_hash"], "fluffy  ")
    assert not check_answer(rows[0]["answer_hash"], "fluffy2")


def test_duplicate_email_is_rejected(client, db):
    # seeded as lowercase, so a different case should still count as taken
    res = client.post("/register", data=_registration(email="Jordan.Renter@example.com"))
    assert res.status_code == 200
    assert "already an account" in res.get_data(as_text=True)
    count = db.execute("SELECT COUNT(*) FROM users WHERE email = 'jordan.renter@example.com'").fetchone()[0]
    assert count == 1


def test_register_needs_three_different_questions(client, db):
    res = client.post("/register", data=_registration(question_2=QUESTIONS[0]))
    assert "three different questions" in res.get_data(as_text=True)
    assert db.execute("SELECT COUNT(*) FROM users WHERE email = 'new.renter@example.com'").fetchone()[0] == 0


def test_register_validation_messages(client):
    res = client.post(
        "/register",
        data=_registration(full_name=" ", email="not-an-email", password="short", confirm_password="short", answer_3=" "),
    )
    html = res.get_data(as_text=True)
    assert "Enter your name." in html
    assert "valid email" in html
    assert "at least 8 characters" in html
    assert "Enter an answer." in html


def test_register_mismatched_passwords(client):
    res = client.post("/register", data=_registration(confirm_password="different1"))
    assert "match" in res.get_data(as_text=True)


def test_failed_register_doesnt_create_a_session(client):
    res = client.post("/register", data=_registration(email="bad"))
    assert "Set-Cookie" not in res.headers


# ---- login -------------------------------------------------------------------


def test_login_with_demo_account(client, login):
    res = login()
    assert res.status_code == 302
    assert "Set-Cookie" in res.headers
    assert "Jordan Rivera" in client.get("/").get_data(as_text=True)  # name shows in the nav


def test_login_email_is_case_insensitive(login):
    assert login(email="JORDAN.RENTER@example.com").status_code == 302


def test_wrong_password(client, login):
    res = login(password="wrong-password")
    assert res.status_code == 200
    assert "Email or password is incorrect." in res.get_data(as_text=True)
    assert "Set-Cookie" not in res.headers  # failed logins don't get a session either


def test_unknown_email_gets_the_same_message(login):
    res = login(email="nobody@example.com")
    assert "Email or password is incorrect." in res.get_data(as_text=True)


def test_login_creates_exactly_one_server_session(login):
    assert SessionManager.get_instance().active_count() == 0
    login()
    assert SessionManager.get_instance().active_count() == 1


def test_relogin_replaces_old_session(client, login):
    login()
    # logged-in POSTs need the CSRF token, even to /login
    token = _csrf(client.get("/").get_data(as_text=True))
    client.post("/login", data={"email": "sam.renter@example.com", "password": "DriveShare123!", "csrf_token": token})
    assert SessionManager.get_instance().active_count() == 1


def test_login_redirects_to_next(client, login):
    res = client.post(
        "/login", data={"email": "jordan.renter@example.com", "password": "DriveShare123!", "next": "/account"}
    )
    assert res.headers["Location"].endswith("/account")


def test_login_ignores_offsite_next(client):
    res = client.post(
        "/login",
        data={"email": "jordan.renter@example.com", "password": "DriveShare123!", "next": "//evil.example.com"},
    )
    assert "evil" not in res.headers["Location"]


# ---- logout + protected pages ---------------------------------------------------


def test_logout(client, login):
    login()
    token = _csrf(client.get("/account").get_data(as_text=True))
    res = client.post("/logout", data={"csrf_token": token})
    assert res.status_code == 302
    assert SessionManager.get_instance().active_count() == 0
    # back to being anonymous
    assert client.get("/account").status_code == 302


def test_logout_without_csrf_token_is_refused(client, login):
    login()
    res = client.post("/logout")
    assert res.status_code == 400
    assert SessionManager.get_instance().active_count() == 1


def test_account_requires_login(client):
    res = client.get("/account")
    assert res.status_code == 302
    assert "/login?next=/account" in res.headers["Location"]


def test_cross_site_post_is_blocked(client):
    res = client.post(
        "/login",
        data={"email": "jordan.renter@example.com", "password": "DriveShare123!"},
        headers={"Origin": "https://evil.example.com"},
    )
    assert res.status_code == 400


def test_expired_session_logs_you_out(client, login):
    login()
    manager = SessionManager.get_instance()
    for s in list(manager._sessions.values()):
        s.last_seen -= manager.idle_timeout * 2
    assert client.get("/account").status_code == 302


def test_server_restart_logs_everyone_out(client, login):
    # sessions live in the Singleton's memory, so wiping it is what a restart looks like
    login()
    SessionManager.get_instance().clear()
    assert client.get("/account").status_code == 302


def test_account_page_shows_questions_not_answers(client, login):
    login()
    html = client.get("/account").get_data(as_text=True)
    assert "What was the name of your first pet?" in html
    assert "buddy" not in html.lower()
