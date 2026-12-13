"""The NYC GeoSearch geocoder, with HTTP stubbed (it never reaches GeoSearch)."""
import io
import json
import urllib.error
import urllib.parse
import urllib.request

import pytest

from scripts.geocoding import AddressNotFound, GeocoderUnavailable, geosearch_geocode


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
