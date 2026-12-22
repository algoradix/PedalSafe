"""The NYC GeoSearch geocoder, with HTTP stubbed (it never reaches GeoSearch)."""
import io
import json
import urllib.error
import urllib.parse
import urllib.request

import pytest

from scripts.geocoding import (AddressNotFound, GeocoderUnavailable, geocode, geosearch_geocode,
                               in_nyc)


def feature(label, lng, lat):
    """One GeoSearch search result, trimmed to what a real response carries."""
    return {"type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lng, lat]},
            "properties": {"label": label, "layer": "venue", "borough": "Manhattan"}}


def search_response(*features):
    return {"type": "FeatureCollection", "features": list(features)}


@pytest.fixture
def geosearch(monkeypatch):
    """Stub HTTP: answers GeoSearch requests with `geosearch.reply`, or raises `geosearch.error`."""
    class Stub:
        reply = search_response()
        error = None
        requests = []

    def urlopen(request, timeout=None):
        url = request if isinstance(request, str) else request.full_url
        Stub.requests.append((url, timeout))
        if Stub.error is not None:
            raise Stub.error
        return io.BytesIO(json.dumps(Stub.reply).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return Stub


def test_address_geocodes_to_the_top_matchs_lng_lat(geosearch):
    geosearch.reply = search_response(
        feature("WASHINGTON SQUARE, New York, NY, USA", -73.9976, 40.73089),
        feature("200 WASHINGTON SQUARE, New York, NY, USA", -73.99, 40.73),
    )
    assert geosearch_geocode("Washington Square Park") == (-73.9976, 40.73089)


def test_the_typed_address_is_searched_on_geosearch_with_a_timeout(geosearch):
    geosearch.reply = search_response(feature("350 5 AVENUE, New York, NY, USA", -73.985656, 40.748441))
    geosearch_geocode("350 5th Ave")
    [(url, timeout)] = geosearch.requests
    parsed = urllib.parse.urlsplit(url)
    assert parsed.scheme == "https" and parsed.netloc == "geosearch.planninglabs.nyc"
    assert parsed.path == "/v2/search"
    assert urllib.parse.parse_qs(parsed.query)["text"] == ["350 5th Ave"]
    assert timeout is not None and 0 < timeout <= 10


def test_address_without_a_match_is_not_found(geosearch):
    geosearch.reply = search_response()
    with pytest.raises(AddressNotFound) as raised:
        geosearch_geocode("qzxqzxqzx")
    assert raised.value.address == "qzxqzxqzx"


@pytest.mark.parametrize("error", [
    TimeoutError("timed out"),
    urllib.error.URLError(ConnectionRefusedError(61, "Connection refused")),
    urllib.error.HTTPError("https://geosearch.planninglabs.nyc/v2/search", 503,
                           "Service Unavailable", {}, io.BytesIO(b"")),
    urllib.error.HTTPError("https://geosearch.planninglabs.nyc/v2/search", 400,
                           "Bad Request", {}, io.BytesIO(b"{}")),
], ids=["timeout", "connection-error", "server-error", "client-error"])
def test_geosearch_failure_means_the_geocoder_is_unavailable(geosearch, error):
    geosearch.error = error
    with pytest.raises(GeocoderUnavailable):
        geosearch_geocode("Union Square")


def test_a_garbled_geosearch_reply_means_the_geocoder_is_unavailable(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"<html>oops</html>"))
    with pytest.raises(GeocoderUnavailable):
        geosearch_geocode("Union Square")


# --- Places: Photon fallback for names GeoSearch doesn't know ---

@pytest.fixture
def services(monkeypatch):
    """Stub HTTP per service: `replies[host]` is a FeatureCollection or an exception."""
    class Stub:
        replies = {}
        hosts = []

    def urlopen(request, timeout=None):
        url = request if isinstance(request, str) else request.full_url
        host = urllib.parse.urlsplit(url).netloc
        Stub.hosts.append(host)
        reply = Stub.replies[host]
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps(reply).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return Stub


GEOSEARCH = "geosearch.planninglabs.nyc"
PHOTON = "photon.komoot.io"


def test_an_address_geosearch_knows_is_not_looked_up_on_photon(services):
    services.replies = {GEOSEARCH: search_response(feature("7 UNION SQUARE", -73.99, 40.735))}
    assert geocode("7 Union Square") == (-73.99, 40.735)
    assert services.hosts == [GEOSEARCH]


def test_a_place_geosearch_doesnt_know_is_found_on_photon(services):
    services.replies = {GEOSEARCH: search_response(),
                        PHOTON: search_response(feature("Huso's", -74.0104979, 40.7173282))}
    assert geocode("Huso") == (-74.0104979, 40.7173282)
    assert services.hosts == [GEOSEARCH, PHOTON]


def test_photon_is_searched_inside_new_york_city_only(services, monkeypatch):
    seen = []
    services.replies = {GEOSEARCH: search_response(),
                        PHOTON: search_response(feature("Huso's", -74.01, 40.717))}
    original = urllib.request.urlopen
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda request, timeout=None: seen.append(request.full_url) or original(request, timeout))
    geocode("Huso")
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(seen[-1]).query)
    assert query["q"] == ["Huso"]
    west, south, east, north = map(float, query["bbox"][0].split(","))
    assert west < -74.25 and east > -73.70 and south < 40.50 and north > 40.91


def test_a_name_neither_service_knows_is_not_found(services):
    services.replies = {GEOSEARCH: search_response(), PHOTON: search_response()}
    with pytest.raises(AddressNotFound):
        geocode("qzxqzxqzx")


def test_photon_failing_means_the_geocoder_is_unavailable(services):
    services.replies = {GEOSEARCH: search_response(), PHOTON: TimeoutError("timed out")}
    with pytest.raises(GeocoderUnavailable):
        geocode("Huso")


@pytest.mark.parametrize("lng, lat, inside", [
    (-74.0105, 40.7173, True),    # Tribeca
    (-73.7004, 40.7390, True),    # eastern Queens
    (-118.24, 34.05, False),      # Los Angeles
])
def test_in_nyc(lng, lat, inside):
    assert in_nyc(lng, lat) is inside
