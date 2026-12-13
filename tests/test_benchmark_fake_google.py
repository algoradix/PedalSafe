import googlemaps

from benchmark.fake_google import stubbed_google
from benchmark.places import PLACES, ROUTE_PAIRS

FAKE_KEY = "AIza" + "x" * 35


def test_stubbed_client_geocodes_benchmark_places_offline():
    with stubbed_google():
        client = googlemaps.Client(key=FAKE_KEY)
        result = client.geocode("Union Square, New York, NY")
    location = result[0]["geometry"]["location"]
    assert (location["lng"], location["lat"]) == PLACES["Union Square, New York, NY"]


def test_stubbed_client_finds_nothing_for_unknown_address():
    with stubbed_google():
        assert googlemaps.Client(key=FAKE_KEY).geocode("Nowhere, Atlantis") == []


def test_stubbed_bicycling_estimate_is_about_15_kmh():
    # 0.009 degrees of latitude is ~1.0 km; at 15 km/h that is ~4 minutes.
    with stubbed_google():
        matrix = googlemaps.Client(key=FAKE_KEY).distance_matrix(
            origins=(40.0, -74.0), destinations=(40.009, -74.0), mode="bicycling"
        )
    element = matrix["rows"][0]["elements"][0]
    assert element["distance"]["text"] == "1.0 km"
    assert element["duration"]["text"] == "4 mins"


def test_stub_is_removed_after_use():
    with stubbed_google():
        pass
    assert googlemaps.Client.geocode.__module__.startswith("googlemaps")


def test_every_route_pair_uses_known_places():
    assert ROUTE_PAIRS
    for origin, destination in ROUTE_PAIRS:
        assert origin in PLACES and destination in PLACES
