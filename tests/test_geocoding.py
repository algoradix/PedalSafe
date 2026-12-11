"""The Google geocoder, with googlemaps.Client stubbed as in the benchmark."""
import googlemaps
import pytest

from benchmark.fake_google import stubbed_google
from benchmark.places import PLACES
from scripts.geocoding import AddressNotFound, GeocoderUnavailable, google_geocode

FAKE_KEY = "AIza" + "x" * 35


@pytest.fixture(autouse=True)
def google(monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", FAKE_KEY)
    with stubbed_google():
        yield


def test_address_geocodes_to_lng_lat():
    assert google_geocode("Union Square, New York, NY") == PLACES["Union Square, New York, NY"]


def test_address_without_a_match_is_not_found():
    with pytest.raises(AddressNotFound) as raised:
        google_geocode("Nowhere Lane 999")
    assert raised.value.address == "Nowhere Lane 999"


@pytest.mark.parametrize("error", [
    googlemaps.exceptions.ApiError("OVER_QUERY_LIMIT"),
    googlemaps.exceptions.TransportError("connection reset"),
    googlemaps.exceptions.Timeout(),
], ids=["api-error", "transport-error", "timeout"])
def test_google_failure_means_the_geocoder_is_unavailable(monkeypatch, error):
    def geocode(self, *args, **kwargs):
        raise error
    monkeypatch.setattr(googlemaps.Client, "geocode", geocode)
    with pytest.raises(GeocoderUnavailable):
        google_geocode("Union Square, New York, NY")
