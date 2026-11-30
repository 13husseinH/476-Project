"""Start DriveShare locally: `python run.py`, then open http://127.0.0.1:5050

The first run creates and seeds the database automatically.
"""

import os

from driveshare import create_app
from driveshare.db import ensure_database

app = create_app()

if __name__ == "__main__":
    ensure_database(app)
    # not port 5000: macOS AirPlay Receiver grabs that one by default
    port = int(os.environ.get("DRIVESHARE_PORT", "5050"))
    # debug is opt-in, because the debugger page would replace our friendly error pages
    debug = os.environ.get("DRIVESHARE_DEBUG") == "1"
    app.run(host="127.0.0.1", port=port, debug=debug)
