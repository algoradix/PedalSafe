"""Geocoders: a typed address -> (lng, lat), raising AddressNotFound when there is no match."""
from scripts.google_client import gmaps


class AddressNotFound(LookupError):
    def __init__(self, address):
        super().__init__(f"No location found for {address!r}")
        self.address = address


def google_geocode(address):
    """Geocode with the Google Maps client."""
    results = gmaps().geocode(address)
    if not results:
        raise AddressNotFound(address)
    location = results[0]["geometry"]["location"]
    return location["lng"], location["lat"]
