-- DriveShare schema. Rebuild with: python -m flask --app driveshare reset-db
-- Conventions:
--   * money is INTEGER cents (no float rounding issues)
--   * timestamps are UTC text like '2026-11-30T21:15:00Z', and the CHECKs
--     below reject anything else so a local time can't sneak in

DROP TABLE IF EXISTS recovery_lockouts;
DROP TABLE IF EXISTS password_reset_tokens;
DROP TABLE IF EXISTS security_answers;
DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS messages;
DROP TABLE IF EXISTS watches;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS bookings;
DROP TABLE IF EXISTS car_availability;
DROP TABLE IF EXISTS cars;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT    NOT NULL,
    -- NOCASE so Ava@Example.com and ava@example.com count as the same account
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    balance_cents INTEGER NOT NULL DEFAULT 0 CHECK (balance_cents >= 0),
    created_at    TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
);

CREATE TABLE cars (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    model             TEXT    NOT NULL,
    year              INTEGER NOT NULL CHECK (year BETWEEN 1950 AND 2100),
    mileage           INTEGER NOT NULL CHECK (mileage >= 0),
    vehicle_type      TEXT    NOT NULL CHECK (vehicle_type IN ('sedan', 'suv', 'truck', 'coupe', 'minivan', 'convertible')),
    pickup_location   TEXT    NOT NULL,
    daily_price_cents INTEGER NOT NULL CHECK (daily_price_cents > 0),
    -- optional extras. The Builder only fills these in when the owner gives them.
    color             TEXT,
    seats             INTEGER CHECK (seats IS NULL OR seats BETWEEN 1 AND 15),
    description       TEXT,
    created_at        TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    updated_at        TEXT    NOT NULL CHECK (updated_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
);

-- search will filter on location a lot, and owners list their own cars
CREATE INDEX idx_cars_location ON cars (pickup_location);
CREATE INDEX idx_cars_owner ON cars (owner_id);

-- the owner's availability calendar: date ranges when the car can be rented.
-- Dates are plain 'YYYY-MM-DD' (no time or zone). end_date is exclusive,
-- like a hotel checkout: 12-01 to 12-04 means 3 days, and someone else can
-- start on 12-04.
CREATE TABLE car_availability (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    car_id     INTEGER NOT NULL REFERENCES cars(id) ON DELETE CASCADE,
    start_date TEXT    NOT NULL CHECK (start_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    end_date   TEXT    NOT NULL CHECK (end_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (end_date > start_date)
);

CREATE INDEX idx_availability_car ON car_availability (car_id);

-- 3 per user, set at registration. Answers are hashed like passwords.
-- position (1-3) is what the password-recovery chain uses to pick
-- which handler checks which question.
CREATE TABLE security_answers (
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL CHECK (position BETWEEN 1 AND 3),
    question    TEXT    NOT NULL,
    answer_hash TEXT    NOT NULL,
    PRIMARY KEY (user_id, position),
    -- same question twice would make the 3-step recovery pointless
    UNIQUE (user_id, question)
);

-- issued by the last handler in the recovery chain once all 3 answers check out.
-- we only keep a hash of the token: if the DB leaked, nobody could use the
-- stored values to reset passwords.
CREATE TABLE password_reset_tokens (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash  TEXT    NOT NULL UNIQUE,
    created_at  TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    expires_at  TEXT    NOT NULL CHECK (expires_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    -- NULL until the token gets used. Set once, which is what makes it single-use.
    used_at     TEXT    CHECK (used_at IS NULL OR used_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
);

-- wrong-answer counter for password recovery. Hit the limit and recovery
-- is locked for that account for a while, so nobody can guess answers forever.
CREATE TABLE recovery_lockouts (
    user_id         INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until    TEXT    CHECK (locked_until IS NULL OR locked_until GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
);

-- a renter's request for a car. Dates work like car_availability (end exclusive).
-- 'pending' and 'confirmed' both hold the dates. 'declined' and 'expired' free them up.
CREATE TABLE bookings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    car_id      INTEGER NOT NULL REFERENCES cars(id) ON DELETE CASCADE,
    renter_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    start_date  TEXT    NOT NULL CHECK (start_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    end_date    TEXT    NOT NULL CHECK (end_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    total_cents INTEGER NOT NULL CHECK (total_cents > 0),
    status      TEXT    NOT NULL CHECK (status IN ('pending', 'confirmed', 'declined', 'expired')),
    created_at  TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    -- a pending request gives up at this time if the owner never answers
    expires_at  TEXT    NOT NULL CHECK (expires_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    CHECK (end_date > start_date)
);

CREATE INDEX idx_bookings_car ON bookings (car_id, status);
CREATE INDEX idx_bookings_renter ON bookings (renter_id);

-- the last line of defense against double booking. Even if the app code
-- had a bug (or two requests raced), SQLite refuses a second active booking
-- with overlapping dates on the same car.
-- Two ranges overlap when each one starts before the other ends.
CREATE TRIGGER bookings_no_overlap_insert
BEFORE INSERT ON bookings
WHEN NEW.status IN ('pending', 'confirmed')
BEGIN
    SELECT RAISE(ABORT, 'car is already booked for those dates')
    WHERE EXISTS (
        SELECT 1 FROM bookings b
        WHERE b.car_id = NEW.car_id
          AND b.status IN ('pending', 'confirmed')
          AND b.start_date < NEW.end_date
          AND NEW.start_date < b.end_date
    );
END;

-- same check on updates, so flipping an old declined row back to active can't sneak around it
CREATE TRIGGER bookings_no_overlap_update
BEFORE UPDATE OF status, start_date, end_date, car_id ON bookings
WHEN NEW.status IN ('pending', 'confirmed')
BEGIN
    SELECT RAISE(ABORT, 'car is already booked for those dates')
    WHERE EXISTS (
        SELECT 1 FROM bookings b
        WHERE b.car_id = NEW.car_id
          AND b.id != NEW.id
          AND b.status IN ('pending', 'confirmed')
          AND b.start_date < NEW.end_date
          AND NEW.start_date < b.end_date
    );
END;

-- one row per paid booking. UNIQUE booking_id means a booking can't be paid
-- twice, even if the Pay button somehow gets clicked twice.
CREATE TABLE payments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id   INTEGER NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE CASCADE,
    payer_id     INTEGER NOT NULL REFERENCES users(id),
    payee_id     INTEGER NOT NULL REFERENCES users(id),
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    created_at   TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
);

-- in-app notifications. link is an optional page to jump to (like /bookings).
CREATE TABLE notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message    TEXT    NOT NULL,
    link       TEXT,
    created_at TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    read_at    TEXT    CHECK (read_at IS NULL OR read_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
);

CREATE INDEX idx_notifications_user ON notifications (user_id, read_at);

-- a renter watching a car. These rows are the Observer pattern's observer list,
-- kept in the DB so watches survive a server restart. target_price_cents is
-- optional: without it, any price drop counts.
CREATE TABLE watches (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    car_id             INTEGER NOT NULL REFERENCES cars(id) ON DELETE CASCADE,
    renter_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_price_cents INTEGER CHECK (target_price_cents IS NULL OR target_price_cents > 0),
    created_at         TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    UNIQUE (car_id, renter_id)
);

-- owner <-> renter messages, always about a specific car. A "conversation"
-- is just every message between the same two people about the same car.
CREATE TABLE messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    car_id       INTEGER NOT NULL REFERENCES cars(id) ON DELETE CASCADE,
    sender_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    recipient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body         TEXT    NOT NULL CHECK (length(body) BETWEEN 1 AND 2000),
    created_at   TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    CHECK (sender_id != recipient_id)
);

CREATE INDEX idx_messages_sender ON messages (sender_id);
CREATE INDEX idx_messages_recipient ON messages (recipient_id);

-- two-way reviews after a finished trip: the renter reviews the owner, the
-- owner reviews the renter. UNIQUE means one review per person per booking.
CREATE TABLE reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id  INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
    reviewer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reviewee_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment     TEXT    CHECK (comment IS NULL OR length(comment) <= 1000),
    created_at  TEXT    NOT NULL CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    UNIQUE (booking_id, reviewer_id),
    CHECK (reviewer_id != reviewee_id)
);

CREATE INDEX idx_reviews_reviewee ON reviews (reviewee_id);
