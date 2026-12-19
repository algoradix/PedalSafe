"""Google Places Autocomplete (ADR 0003), with HTTP stubbed (it never reaches Google)."""
import io
import json
import urllib.error
import urllib.request

import pytest

from scripts.geocoding import GeocoderUnavailable
from scripts.places import GooglePlaces

KEY = "test-key"


@pytest.fixture
def google(monkeypatch):
    """Stubbed HTTP answering with `google.reply`; records the requests sent."""
    class Google:
        reply = {}
        requests = []

    def urlopen(request, timeout=None):
        assert timeout
        Google.requests.append(request)
        if isinstance(Google.reply, Exception):
            raise Google.reply
        return io.BytesIO(json.dumps(Google.reply).encode())

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return Google


def prediction(place_id, main, secondary):
    return {"placePrediction": {
        "placeId": place_id, "text": {"text": f"{main}, {secondary}"},
        "structuredFormat": {"mainText": {"text": main}, "secondaryText": {"text": secondary}}}}


def test_suggestions_are_split_into_name_and_detail(google):
    google.reply = {"suggestions": [prediction("abc", "Huso's", "Duane Street, New York, NY, USA")]}
    assert GooglePlaces(KEY).suggest("huso") == [{
        "label": "Huso's, Duane Street, New York, NY, USA", "name": "Huso's",
        "detail": "Duane Street, New York, NY, USA", "place_id": "abc"}]


def test_autocomplete_is_restricted_to_nyc_with_the_key_in_a_header(google):
    google.reply = {}
    GooglePlaces(KEY).suggest("huso", "session-1")
    request = google.requests[0]
    body = json.loads(request.data)
    assert request.get_method() == "POST"
    assert request.get_header("X-goog-api-key") == KEY
    assert KEY not in request.full_url
    assert body["input"] == "huso" and body["sessionToken"] == "session-1"
    assert body["locationRestriction"]["rectangle"] == {
        "low": {"latitude": 40.49, "longitude": -74.26},
        "high": {"latitude": 40.92, "longitude": -73.69}}


def test_query_predictions_and_a_malformed_session_are_dropped(google):
    google.reply = {"suggestions": [{"queryPrediction": {"text": {"text": "pizza"}}},
                                    prediction("abc", "Huso's", "")]}
    assert [s["place_id"] for s in GooglePlaces(KEY).suggest("huso", "bad session!")] == ["abc"]
    assert "sessionToken" not in json.loads(google.requests[0].data)


def test_a_picked_place_is_located_in_the_same_session(google):
    google.reply = {"location": {"latitude": 40.7173, "longitude": -74.0105}}
    assert GooglePlaces(KEY).locate("abc", "session-1") == (-74.0105, 40.7173)
    request = google.requests[0]
    assert request.full_url == "https://places.googleapis.com/v1/places/abc?sessionToken=session-1"
    assert request.get_header("X-goog-fieldmask") == "location"


@pytest.mark.parametrize("place_id", ["", "../places:autocomplete", "a/b", "a?b"])
def test_a_malformed_place_id_is_refused_before_calling_google(google, place_id):
    with pytest.raises(LookupError):
        GooglePlaces(KEY).locate(place_id)
    assert google.requests == []


@pytest.mark.parametrize("reply", [
    urllib.error.URLError("unreachable"), TimeoutError("timed out"),
    urllib.error.HTTPError("u", 403, "Forbidden", None, None)])
def test_google_failing_means_the_service_is_unavailable(google, reply):
    google.reply = reply
    with pytest.raises(GeocoderUnavailable):
        GooglePlaces(KEY).suggest("huso")


def test_a_reply_without_a_location_means_the_service_is_unavailable(google):
    google.reply = {}
    with pytest.raises(GeocoderUnavailable):
        GooglePlaces(KEY).locate("abc")
