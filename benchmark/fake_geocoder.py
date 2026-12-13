"""Offline stand-in for the geocoder, so the benchmark never calls GeoSearch.

``app()`` builds the real app around the built Street Network with this fake
geocoder, so runs are offline and deterministic and measure only our own
server-side work.
"""

from benchmark.places import PLACES
from scripts.geocoding import AddressNotFound


def fake_geocode(address):
    """The fixed (lng, lat) of a benchmark address; AddressNotFound for any other."""
    if address not in PLACES:
        raise AddressNotFound(address)
    return PLACES[address]


def app():
    """The production app, geocoded with ``fake_geocode`` instead of GeoSearch."""
    from scripts import routing
    from scripts.web import create_app

    return create_app(routing.load_network(routing.NETWORK_PATH), fake_geocode)
