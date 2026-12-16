"""Geocoders: a typed address -> (lng, lat).

They raise AddressNotFound when there is no match, and GeocoderUnavailable
when the geocoding service fails or can't be reached.

Addresses are looked up with NYC GeoSearch (see docs/adr/0001), which is free
and needs no API key. GeoSearch knows street addresses and landmarks but not
businesses, so `geocode` falls back to Photon (OpenStreetMap places, also free
and keyless; docs/adr/0002), limited to New York City, for names like a restaurant.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

GEOSEARCH_SEARCH_URL = "https://geosearch.planninglabs.nyc/v2/search"
GEOSEARCH_TIMEOUT_S = 5
PHOTON_SEARCH_URL = "https://photon.komoot.io/api/"
PHOTON_TIMEOUT_S = 5
# (west, south, east, north): the five boroughs, with a little margin.
NYC_BBOX = (-74.26, 40.49, -73.69, 40.92)
USER_AGENT = "PedalSafe route planner"


class AddressNotFound(LookupError):
    def __init__(self, address):
        super().__init__(f"No location found for {address!r}")
        self.address = address


class GeocoderUnavailable(RuntimeError):
    """The geocoding service failed or couldn't be reached."""


def geocode(address):
    """An address or a place name: GeoSearch's top match, else Photon's in NYC."""
    try:
        return geosearch_geocode(address)
    except AddressNotFound:
        return photon_geocode(address)


def geosearch_geocode(address):
    """Geocode with NYC GeoSearch: the top match's (lng, lat)."""
    url = GEOSEARCH_SEARCH_URL + "?" + urllib.parse.urlencode({"text": address, "size": 1})
    return _top_match(address, url, GEOSEARCH_TIMEOUT_S)


def photon_geocode(address):
    """Geocode with Photon, inside New York City only: the top match's (lng, lat)."""
    url = PHOTON_SEARCH_URL + "?" + urllib.parse.urlencode(
        {"q": address, "limit": 1, "bbox": ",".join(map(str, NYC_BBOX))})
    return _top_match(address, url, PHOTON_TIMEOUT_S)


def in_nyc(lng, lat):
    west, south, east, north = NYC_BBOX
    return west <= lng <= east and south <= lat <= north


def _top_match(address, url, timeout):
    """(lng, lat) of the first feature a GeoJSON search service answers `url` with."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            features = json.load(response)["features"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        # OSError covers timeouts, connection errors and (as HTTPError) non-2xx replies.
        raise GeocoderUnavailable(f"Geocoding {address!r} failed: {error!r}") from error
    if not features:
        raise AddressNotFound(address)
    lng, lat = features[0]["geometry"]["coordinates"]
    return lng, lat
