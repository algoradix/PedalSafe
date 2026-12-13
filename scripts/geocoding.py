"""Geocoders: a typed address -> (lng, lat).

They raise AddressNotFound when there is no match, and GeocoderUnavailable
when the geocoding service fails or can't be reached.

Addresses are looked up with NYC GeoSearch (see docs/adr/0001), which is free
and needs no API key.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

GEOSEARCH_SEARCH_URL = "https://geosearch.planninglabs.nyc/v2/search"
GEOSEARCH_TIMEOUT_S = 5


class AddressNotFound(LookupError):
    def __init__(self, address):
        super().__init__(f"No location found for {address!r}")
        self.address = address


class GeocoderUnavailable(RuntimeError):
    """The geocoding service failed or couldn't be reached."""


def geosearch_geocode(address):
    """Geocode with NYC GeoSearch: the top match's (lng, lat)."""
    url = GEOSEARCH_SEARCH_URL + "?" + urllib.parse.urlencode({"text": address, "size": 1})
    try:
        with urllib.request.urlopen(url, timeout=GEOSEARCH_TIMEOUT_S) as response:
            features = json.load(response)["features"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        # OSError covers timeouts, connection errors and (as HTTPError) non-2xx replies.
        raise GeocoderUnavailable(f"Geocoding {address!r} failed: {error!r}") from error
    if not features:
        raise AddressNotFound(address)
    lng, lat = features[0]["geometry"]["coordinates"]
    return lng, lat
