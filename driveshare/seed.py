"""Demo data so the app has something to show right after setup.

Every demo account uses the same password (DEMO_PASSWORD) so anyone on the
team can log in as any of them during the presentation. When a feature lands
(availability, bookings, reviews...), add its demo rows here too.
"""

from datetime import timedelta
from functools import lru_cache

from werkzeug.security import generate_password_hash

from .security_questions import hash_answer
from .timeutil import to_utc_string, utc_now

DEMO_PASSWORD = "DriveShare123!"

# every demo account gets the same 3 questions/answers so password recovery
# is easy to demo. Answers aren't case-sensitive.
DEMO_SECURITY_QA = [
    ("What was the name of your first pet?", "buddy"),
    ("What city were you born in?", "dearborn"),
    ("What was the make of your first car?", "honda"),
]

# (full_name, email, starting balance in cents)
OWNERS = [
    ("Ava Thompson", "ava.owner@example.com", 25_000),
    ("Marcus Lee", "marcus.owner@example.com", 25_000),
    ("Priya Patel", "priya.owner@example.com", 25_000),
]

# renters start with more money so the payment demo has room to work
RENTERS = [
    ("Jordan Rivera", "jordan.renter@example.com", 150_000),
    ("Sam Nguyen", "sam.renter@example.com", 150_000),
    ("Leah Kim", "leah.renter@example.com", 150_000),
]

# (owner email, model, year, mileage, type, pickup location, daily price in cents)
CARS = [
    ("ava.owner@example.com", "Toyota Camry", 2021, 34_500, "sedan", "Dearborn, MI", 4_500),
    ("ava.owner@example.com", "Honda CR-V", 2022, 18_200, "suv", "Dearborn, MI", 6_200),
    ("marcus.owner@example.com", "Ford F-150", 2020, 51_000, "truck", "Detroit, MI", 8_500),
    ("marcus.owner@example.com", "Chevrolet Malibu", 2019, 62_300, "sedan", "Detroit, MI", 3_900),
    ("marcus.owner@example.com", "Chrysler Pacifica", 2021, 40_100, "minivan", "Detroit, MI", 7_400),
    ("priya.owner@example.com", "Ford Mustang", 2022, 12_800, "convertible", "Ann Arbor, MI", 9_900),
    ("priya.owner@example.com", "Tesla Model 3", 2023, 9_600, "sedan", "Ann Arbor, MI", 8_900),
]


@lru_cache(maxsize=None)
def _demo_hashes():
    """Hash the demo password and answers once per process and reuse them.

    scrypt is slow on purpose. Hashing 4 values for each of 6 users made
    reset-db laggy, and the test suite (which reseeds for every test) crawl.
    """
    return generate_password_hash(DEMO_PASSWORD), [hash_answer(a) for _, a in DEMO_SECURITY_QA]


def seed_database(conn):
    """Insert the demo users and cars. Expects freshly created, empty tables."""
    password_hash, answer_hashes = _demo_hashes()

    # stagger created_at a bit so "newest first" lists have a real order
    start = utc_now() - timedelta(days=30)

    user_ids = {}
    for i, (name, email, balance) in enumerate(OWNERS + RENTERS):
        cur = conn.execute(
            "INSERT INTO users (full_name, email, password_hash, balance_cents, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (name, email, password_hash, balance, to_utc_string(start + timedelta(hours=i))),
        )
        user_ids[email] = cur.lastrowid
        for position, ((question, _), answer_hash) in enumerate(zip(DEMO_SECURITY_QA, answer_hashes), start=1):
            conn.execute(
                "INSERT INTO security_answers (user_id, position, question, answer_hash) VALUES (?, ?, ?, ?)",
                (cur.lastrowid, position, question, answer_hash),
            )

    for i, (owner_email, model, year, mileage, vtype, location, price) in enumerate(CARS):
        stamp = to_utc_string(start + timedelta(days=1, hours=i))
        conn.execute(
            "INSERT INTO cars (owner_id, model, year, mileage, vehicle_type, pickup_location,"
            " daily_price_cents, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_ids[owner_email], model, year, mileage, vtype, location, price, stamp, stamp),
        )
