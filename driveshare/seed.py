"""Demo data so the app has something to show right after setup.

Every demo account uses the same password (DEMO_PASSWORD) so anyone on the
team can log in as any of them during the presentation.
"""

from datetime import timedelta
from functools import lru_cache

from werkzeug.security import generate_password_hash

from .models import car as car_model
from .patterns.builder import ListingDirector, SeedListingBuilder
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

# (owner email, listing spec). Extras are optional on purpose, so the demo
# shows listings with and without them.
CARS = [
    ("ava.owner@example.com", {"model": "Toyota Camry", "year": 2021, "mileage": 34_500, "type": "sedan",
                               "location": "Dearborn, MI", "price_cents": 4_500, "color": "Silver", "seats": 5}),
    ("ava.owner@example.com", {"model": "Honda CR-V", "year": 2022, "mileage": 18_200, "type": "suv",
                               "location": "Dearborn, MI", "price_cents": 6_200,
                               "description": "Roomy and great on gas. Bike rack available."}),
    ("marcus.owner@example.com", {"model": "Ford F-150", "year": 2020, "mileage": 51_000, "type": "truck",
                                  "location": "Detroit, MI", "price_cents": 8_500, "color": "Black"}),
    ("marcus.owner@example.com", {"model": "Chevrolet Malibu", "year": 2019, "mileage": 62_300, "type": "sedan",
                                  "location": "Detroit, MI", "price_cents": 3_900}),
    ("marcus.owner@example.com", {"model": "Chrysler Pacifica", "year": 2021, "mileage": 40_100, "type": "minivan",
                                  "location": "Detroit, MI", "price_cents": 7_400, "seats": 7,
                                  "description": "Perfect for family trips."}),
    ("priya.owner@example.com", {"model": "Ford Mustang", "year": 2022, "mileage": 12_800, "type": "convertible",
                                 "location": "Ann Arbor, MI", "price_cents": 9_900, "color": "Red", "seats": 4}),
    ("priya.owner@example.com", {"model": "Tesla Model 3", "year": 2023, "mileage": 9_600, "type": "sedan",
                                 "location": "Ann Arbor, MI", "price_cents": 8_900, "color": "White",
                                 "description": "Autopilot, home charger at pickup."}),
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

    # demo cars go through the same Builder + Director as the "list a car"
    # form, just with a different concrete builder
    director = ListingDirector()
    for owner_email, spec in CARS:
        builder = SeedListingBuilder(user_ids[owner_email], spec)
        director.construct(builder)
        car_model.create_listing(builder.get_result())
