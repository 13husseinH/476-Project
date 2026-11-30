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


def seed_activity(conn):
    """Bookings, payments, reviews, watches, messages, and notifications, so every page has something on it.

    Dates are relative to today, so the demo looks the same whenever it's reset.
    Each piece is set up so there's still something left to try live:
      - Jordan has a pending request Marcus can confirm or decline
      - Leah has a confirmed trip she hasn't paid for yet
      - Sam has a finished trip that nobody has reviewed yet
    """
    now = utc_now()
    today = now.date()

    def ago(days=0, hours=0):
        return to_utc_string(now - timedelta(days=days, hours=hours))

    def user_id(email):
        return conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()[0]

    def car(model):
        return conn.execute("SELECT * FROM cars WHERE model = ?", (model,)).fetchone()

    def book(renter, model, start_offset, days, status, paid=False):
        """Insert a booking (and its payment, if paid). Returns (booking_id, car row, total)."""
        c = car(model)
        start = today + timedelta(days=start_offset)
        total = days * c["daily_price_cents"]
        created = ago(days=max(1, -start_offset + days + 2))
        cur = conn.execute(
            "INSERT INTO bookings (car_id, renter_id, start_date, end_date, total_cents, status, created_at, expires_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (c["id"], user_id(renter), start.isoformat(), (start + timedelta(days=days)).isoformat(), total, status,
             created, to_utc_string(now + timedelta(hours=20)) if status == "pending" else created),
        )
        if paid:
            # same thing RealPaymentService does: move the money and record it
            conn.execute("UPDATE users SET balance_cents = balance_cents - ? WHERE id = ?", (total, user_id(renter)))
            conn.execute("UPDATE users SET balance_cents = balance_cents + ? WHERE id = ?", (total, c["owner_id"]))
            conn.execute(
                "INSERT INTO payments (booking_id, payer_id, payee_id, amount_cents, created_at) VALUES (?, ?, ?, ?, ?)",
                (cur.lastrowid, user_id(renter), c["owner_id"], total, created),
            )
        return cur.lastrowid, c, total

    def review(booking_id, reviewer, reviewee, rating, comment, days_ago):
        conn.execute(
            "INSERT INTO reviews (booking_id, reviewer_id, reviewee_id, rating, comment, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (booking_id, user_id(reviewer), user_id(reviewee), rating, comment, ago(days=days_ago)),
        )

    def message(model, sender, recipient, body, hours_ago):
        conn.execute(
            "INSERT INTO messages (car_id, sender_id, recipient_id, body, created_at) VALUES (?, ?, ?, ?, ?)",
            (car(model)["id"], user_id(sender), user_id(recipient), body, ago(hours=hours_ago)),
        )

    def notify(email, text, link, hours_ago, read=False):
        stamp = ago(hours=hours_ago)
        conn.execute(
            "INSERT INTO notifications (user_id, message, link, created_at, read_at) VALUES (?, ?, ?, ?, ?)",
            (user_id(email), text, link, stamp, stamp if read else None),
        )

    jordan, sam, leah = "jordan.renter@example.com", "sam.renter@example.com", "leah.renter@example.com"
    ava, marcus, priya = "ava.owner@example.com", "marcus.owner@example.com", "priya.owner@example.com"

    # finished trips: paid, and reviewed both ways / one way / not at all
    camry_trip, _, camry_total = book(jordan, "Toyota Camry", -20, 3, "confirmed", paid=True)
    review(camry_trip, jordan, ava, 5, "Super easy pickup and the car was spotless.", 16)
    review(camry_trip, ava, jordan, 5, "Great renter, brought it back with a full tank.", 16)
    truck_trip, _, _ = book(sam, "Ford F-150", -12, 2, "confirmed", paid=True)
    review(truck_trip, sam, marcus, 4, "Truck ran great. Pickup was a few minutes late.", 9)
    book(sam, "Honda CR-V", -6, 2, "confirmed", paid=True)

    # upcoming: one confirmed but unpaid, one still waiting on the owner
    book(leah, "Ford Mustang", 20, 3, "confirmed")
    malibu = car("Chevrolet Malibu")
    book(jordan, "Chevrolet Malibu", 14, 2, "pending")

    conn.execute(
        "INSERT INTO watches (car_id, renter_id, target_price_cents, created_at) VALUES (?, ?, ?, ?)",
        (car("Tesla Model 3")["id"], user_id(leah), 8_000, ago(days=3)),
    )
    conn.execute(
        "INSERT INTO watches (car_id, renter_id, target_price_cents, created_at) VALUES (?, ?, NULL, ?)",
        (car("Chrysler Pacifica")["id"], user_id(jordan), ago(days=2)),
    )

    message("Chevrolet Malibu", jordan, marcus, "Hi Marcus! Is the Malibu okay for a trip to Chicago?", 30)
    message("Chevrolet Malibu", marcus, jordan, "Sure, no mileage limit. Just bring it back clean.", 28)
    message("Ford Mustang", leah, priya, "Could I pick up the Mustang a bit early, around 8am?", 20)
    message("Ford Mustang", priya, leah, "8am works, see you then!", 19)

    notify(marcus, f"Jordan Rivera wants to book your {malibu['year']} Chevrolet Malibu.", "/bookings", 26)
    notify(leah, "Your booking for the 2022 Ford Mustang was confirmed. You can pay for it on your bookings page.", "/bookings", 18)
    notify(ava, f"Jordan Rivera paid you ${camry_total / 100:,.2f} for the 2021 Toyota Camry.", "/bookings", 24 * 19, read=True)
    notify(jordan, "Ava Thompson left you a 5-star review.", "/account", 24 * 16)
    notify(jordan, "New message from Marcus Lee about the 2019 Chevrolet Malibu.", f"/messages/{malibu['id']}/{user_id(marcus)}", 28)
