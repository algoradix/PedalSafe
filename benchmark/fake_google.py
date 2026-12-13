"""Offline stand-in for the Google Maps geocoding call the app makes.

Stubbing happens on ``googlemaps.Client`` itself, so whatever code builds a
client gets canned, deterministic answers for the benchmark's fixed addresses
and the benchmark measures only our own server-side work.
"""

import contextlib
from unittest import mock

import googlemaps

from benchmark.places import PLACES


def _geocode(self, address, *args, **kwargs):
    """Google-shaped geocode result; ``[]`` (no match) for unknown addresses."""
    if address not in PLACES:
        return []
    lng, lat = PLACES[address]
    return [{"formatted_address": address, "geometry": {"location": {"lat": lat, "lng": lng}}}]


@contextlib.contextmanager
def stubbed_google():
    """Patch ``googlemaps.Client.geocode`` for the duration."""
    with mock.patch.object(googlemaps.Client, "geocode", _geocode):
        yield
