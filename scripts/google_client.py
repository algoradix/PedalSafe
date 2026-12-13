"""The shared Google Maps client, used for geocoding and travel-time estimates."""
from functools import cache

import googlemaps

from scripts.config import google_maps_key

# What a Google Maps call raises when the service fails or can't be reached.
GOOGLE_ERRORS = (
    googlemaps.exceptions.ApiError,
    googlemaps.exceptions.TransportError,
    googlemaps.exceptions.Timeout,
)


@cache
def gmaps():
    # created on first use so modules import without a key (e.g. in tests)
    return googlemaps.Client(key=google_maps_key())
