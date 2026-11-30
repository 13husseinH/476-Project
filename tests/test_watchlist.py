"""Watchlist: the Observer classes on their own, then watching through the pages."""

import re
from datetime import timedelta

from driveshare.models import watch as watch_model
from driveshare.patterns.observer import Observer, RenterWatcher, WatchedCar
from driveshare.timeutil import now_string, to_utc_string, today_utc, utc_now

RENTER = "jordan.renter@example.com"


def _ids(db):
    car = db.execute(
        "SELECT cars.id FROM cars JOIN users u ON u.id = owner_id WHERE u.email = 'ava.owner@example.com' ORDER BY cars.id"
    ).fetchone()["id"]
    renter = db.execute("SELECT id FROM users WHERE email = ?", (RENTER,)).fetchone()["id"]
    return car, renter


def _notes(db, renter_id):
    return [r["message"] for r in db.execute("SELECT message FROM notifications WHERE user_id = ? ORDER BY id", (renter_id,))]


class SpyObserver(Observer):
    """Fake observer that just remembers what it saw."""

    def __init__(self):
        self.seen = []

    def update(self, subject):
        self.seen.append(subject.last_change)


# ---- Subject / Observer basics -----------------------------------------------------------


def test_register_notify_remove(db):
    car_id, _ = _ids(db)
    subject = WatchedCar.load(car_id)
    spy = SpyObserver()
    subject.register_observer(spy)
    subject.set_price(1000)
    subject.remove_observer(spy)
    subject.set_price(900)
    assert spy.seen == ["price"]  # nothing after it was removed


def test_load_registers_one_watcher_per_watch_row(db):
    car_id, renter_id = _ids(db)
    watch_model.save(car_id, renter_id, None)
    assert len(WatchedCar.load(car_id)._observers) == 1


# ---- RenterWatcher rules ------------------------------------------------------------------


def _watch_and_set_price(db, target, new_price):
    car_id, renter_id = _ids(db)
    watch_model.save(car_id, renter_id, target)
    WatchedCar.load(car_id).set_price(new_price)
    return _notes(db, renter_id)


def test_price_drop_to_target_notifies(db):
    # demo Camry is $45/day
    notes = _watch_and_set_price(db, target=4000, new_price=3900)
    assert len(notes) == 1 and "$39.00" in notes[0]


def test_drop_that_misses_the_target_doesnt_notify(db):
    assert _watch_and_set_price(db, target=3000, new_price=4000) == []


def test_price_increase_doesnt_notify(db):
    assert _watch_and_set_price(db, target=None, new_price=5000) == []


def test_any_drop_notifies_without_a_target(db):
    assert len(_watch_and_set_price(db, target=None, new_price=4400)) == 1


def test_new_availability_notifies(db):
    car_id, renter_id = _ids(db)
    watch_model.save(car_id, renter_id, 1000)  # the target only matters for price drops
    start = today_utc() + timedelta(days=120)
    WatchedCar.load(car_id).add_availability(start, start + timedelta(days=7))
    assert "has dates available" in _notes(db, renter_id)[0]


def test_watcher_without_matching_change_stays_quiet(db):
    car_id, renter_id = _ids(db)
    subject = WatchedCar.load(car_id)
    subject.last_change = "something else"
    RenterWatcher(renter_id).update(subject)
    assert _notes(db, renter_id) == []


# ---- through the pages ----------------------------------------------------------------------


def _csrf(html):
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)


def test_watch_then_owner_drops_price(client, login, db):
    car_id, renter_id = _ids(db)
    login()
    page = client.get(f"/cars/{car_id}").get_data(as_text=True)
    client.post(f"/cars/{car_id}/watch", data={"target_price": "40", "csrf_token": _csrf(page)})
    assert "Toyota Camry" in client.get("/watchlist").get_data(as_text=True)

    client.post("/logout", data={"csrf_token": _csrf(page)})
    login(email="ava.owner@example.com")
    page = client.get(f"/cars/{car_id}/edit").get_data(as_text=True)
    client.post(f"/cars/{car_id}/price", data={"daily_price": "38", "csrf_token": _csrf(page)})
    assert any("Price drop" in n for n in _notes(db, renter_id))


def test_unwatch_stops_notifications(client, login, db):
    car_id, renter_id = _ids(db)
    login()
    page = client.get(f"/cars/{car_id}").get_data(as_text=True)
    client.post(f"/cars/{car_id}/watch", data={"target_price": "", "csrf_token": _csrf(page)})
    client.post(f"/cars/{car_id}/unwatch", data={"csrf_token": _csrf(page)})
    WatchedCar.load(car_id).set_price(100)
    assert _notes(db, renter_id) == []


def test_owner_cant_watch_own_car(client, login, db):
    car_id, _ = _ids(db)
    login(email="ava.owner@example.com")
    page = client.get(f"/cars/{car_id}").get_data(as_text=True)
    client.post(f"/cars/{car_id}/watch", data={"csrf_token": _csrf(page)})
    assert db.execute("SELECT COUNT(*) FROM watches").fetchone()[0] == 0


def test_expired_request_tells_watchers_dates_opened(client, db):
    car_id, renter_id = _ids(db)
    watch_model.save(car_id, renter_id, None)
    sam = db.execute("SELECT id FROM users WHERE email = 'sam.renter@example.com'").fetchone()["id"]
    start = today_utc() + timedelta(days=3)
    db.execute(
        "INSERT INTO bookings (car_id, renter_id, start_date, end_date, total_cents, status, created_at, expires_at)"
        " VALUES (?, ?, ?, ?, 100, 'pending', ?, ?)",
        (car_id, sam, start.isoformat(), (start + timedelta(days=1)).isoformat(), now_string(),
         to_utc_string(utc_now() - timedelta(hours=1))),
    )
    db.commit()
    client.get("/")  # the expiry sweep runs on any request
    assert any("has dates available" in n for n in _notes(db, renter_id))
