"""Offline stand-in for the Google Maps calls the app makes.

Stubbing happens on ``googlemaps.Client`` itself, so whatever code builds a
client (today's route planner, or the refactored geocoder) gets canned,
deterministic answers for the benchmark's fixed addresses and the benchmark
measures only our own server-side work.
"""

import contextlib
import math
from unittest import mock

import googlemaps

from benchmark.places import PLACES

BICYCLING_SPEED_KMH = 15.0
EARTH_RADIUS_KM = 6371.0


def _geocode(self, address, *args, **kwargs):
    """Google-shaped geocode result; ``[]`` (no match) for unknown addresses."""
    if address not in PLACES:
        return []
    lng, lat = PLACES[address]
    return [{"formatted_address": address, "geometry": {"location": {"lat": lat, "lng": lng}}}]


def _as_lat_lng(point):
    if isinstance(point, (list, tuple)) and len(point) == 1:
        point = point[0]
    if isinstance(point, str):
        return PLACES[point][1], PLACES[point][0]
    return float(point[0]), float(point[1])


def _haversine_km(a, b):
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def _distance_matrix(self, origins, destinations, *args, **kwargs):
    """Google-shaped single-element matrix: straight-line km at a steady bicycling speed."""
    km = _haversine_km(_as_lat_lng(origins), _as_lat_lng(destinations))
    minutes = max(1, round(km / BICYCLING_SPEED_KMH * 60))
    element = {
        "status": "OK",
        "distance": {"text": f"{km:.1f} km", "value": round(km * 1000)},
        "duration": {"text": f"{minutes} mins", "value": minutes * 60},
    }
    return {"status": "OK", "rows": [{"elements": [element]}]}


@contextlib.contextmanager
def stubbed_google():
    """Patch ``googlemaps.Client`` geocode/distance_matrix for the duration."""
    with mock.patch.object(googlemaps.Client, "geocode", _geocode), \
         mock.patch.object(googlemaps.Client, "distance_matrix", _distance_matrix):
        yield
