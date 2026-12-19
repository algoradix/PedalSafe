"""The production web app: the built Street Network, geocoded with NYC GeoSearch
(and Photon for places GeoSearch doesn't know), with Address Suggestions from
Google Places Autocomplete (ADR 0003).

Serve with e.g. `gunicorn main:app`, after `python -m scripts.build_network`.
Set PEDALSAFE_GOOGLE_API_KEY (in the environment or in a local `.env` file) for
Address Suggestions; without it the app still plans Routes from typed addresses.
"""
import os
from pathlib import Path

from scripts import routing
from scripts.geocoding import geocode
from scripts.places import GooglePlaces
from scripts.web import create_app


def load_env_file(path=Path(__file__).resolve().parent / ".env"):
    """Set KEY=VALUE lines from a local .env file, without overriding the environment.

    A missing or unreadable .env (e.g. under a sandbox that denies it) is skipped.
    """
    try:
        text = path.read_text()
    except OSError:
        return
    for line in text.splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


load_env_file()
api_key = os.environ.get("PEDALSAFE_GOOGLE_API_KEY", "").strip()

# Loaded once at startup; fails fast if the build command hasn't been run.
app = create_app(routing.load_network(routing.NETWORK_PATH), geocode,
                 GooglePlaces(api_key) if api_key else None)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)
