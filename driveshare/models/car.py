"""Read queries for cars. The listing-builder branch adds create/update."""

from ..db import get_db


def list_newest(limit=6):
    """Most recently listed cars, with the owner's name for the card."""
    return get_db().execute(
        "SELECT cars.*, users.full_name AS owner_name"
        " FROM cars JOIN users ON users.id = cars.owner_id"
        " ORDER BY cars.created_at DESC, cars.id DESC"
        " LIMIT ?",
        (limit,),
    ).fetchall()
