"""Geocoders: a typed address -> (lng, lat).

They raise AddressNotFound when there is no match, and GeocoderUnavailable
when the geocoding service fails or can't be reached.
"""
from scripts.google_client import GOOGLE_ERRORS, gmaps


class AddressNotFound(LookupError):
    def __init__(self, address):
        super().__init__(f"No location found for {address!r}")
        self.address = address


class GeocoderUnavailable(RuntimeError):
    """The geocoding service failed or couldn't be reached."""


def google_geocode(address):
    """Geocode with the Google Maps client."""
    try:
        results = gmaps().geocode(address)
    except GOOGLE_ERRORS as error:
        raise GeocoderUnavailable(f"Geocoding {address!r} failed: {error!r}") from error
    if not results:
        raise AddressNotFound(address)
    location = results[0]["geometry"]["location"]
    return location["lng"], location["lat"]
