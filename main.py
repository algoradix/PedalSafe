"""The production web app: the built Street Network, geocoded with Google.

Serve with e.g. `gunicorn main:app`, after `python -m scripts.build_network`.
"""
from scripts import routing
from scripts.geocoding import google_geocode
from scripts.web import create_app

# Loaded once at startup; fails fast if the build command hasn't been run.
app = create_app(routing.load_network(routing.NETWORK_PATH), google_geocode)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)
