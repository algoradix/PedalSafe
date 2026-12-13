"""The web app, built by the app factory around a small fixture Street Network.

Geocoding is a fake (a dict lookup); the Google travel-time call is stubbed on
googlemaps.Client as in the benchmark.
"""
import re

import geopandas
import googlemaps
import pytest
from shapely.geometry import LineString

from benchmark.fake_google import stubbed_google
from scripts import routing
from scripts.geocoding import AddressNotFound, GeocoderUnavailable
from scripts.web import create_app

from tests.conftest import MIDWAY, UNION_SQ, WASHINGTON_SQ

FAKE_KEY = "AIza" + "x" * 35
ADDRESSES = {"Washington Square Park": WASHINGTON_SQ, "Union Square": UNION_SQ}


def fake_geocoder(address):
    if address == "Google is down":
        raise GeocoderUnavailable("Google Maps timed out")
    if address not in ADDRESSES:
        raise AddressNotFound(address)
    return ADDRESSES[address]


@pytest.fixture
def serve(monkeypatch):
    """Test client for the app on a given Street Network."""
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", FAKE_KEY)
    with stubbed_google():
        yield lambda network: create_app(network, fake_geocoder).test_client()


@pytest.fixture
def client(serve, network_file):
    return serve(routing.load_network(network_file))


def one_way_towards_washington_sq():
    """Washington Square <-> Midway, but Union Square -> Midway is one-way."""
    def street(trafdir, *points):
        return {"geometry": LineString(points), "trafdir": trafdir, "bike_trafd": None,
                "bike_lane": "2", "rw_type": "1", "shape_leng": "1500"}
    return routing.build_network(geopandas.GeoDataFrame(
        [street("TW", WASHINGTON_SQ, MIDWAY), street("FT", UNION_SQ, MIDWAY)], geometry="geometry"
    ))


def protected_detour_or_direct_no_lane(direct_ft, detour_ft):
    """Washington Square -> Union Square: a direct street with no bike lane, or a
    Class I detour via a point off to the side, each half `detour_ft` / 2 long."""
    aside = (-73.9900, 40.7310)
    def street(bike_lane, length, *points):
        return {"geometry": LineString(points), "trafdir": "TW", "bike_trafd": None,
                "bike_lane": bike_lane, "rw_type": "1", "shape_leng": str(length)}
    return routing.build_network(geopandas.GeoDataFrame([
        street(None, direct_ft, WASHINGTON_SQ, UNION_SQ),
        street("1", detour_ft / 2, WASHINGTON_SQ, aside),
        street("1", detour_ft / 2, aside, UNION_SQ),
    ], geometry="geometry"))


def distance_mi(page):
    """The Route distance shown to the rider."""
    return float(re.search(r"Distance \(mi\): </b>\s*<span>\s*([\d.]+)", page).group(1))


def plan(client, origin="Washington Square Park", destination="Union Square"):
    return client.post("/", data={"origin": origin, "destination": destination})


def test_route_page_shows_a_map_with_distance_and_time(client):
    response = plan(client)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "leaflet" in page.lower()
    assert "Distance (mi)" in page and "0.57" in page  # 3000 ft of Segments
    assert "Travel time (min)" in page


def google_bicycling(element):
    """Stub the Distance Matrix to answer with this one element."""
    def distance_matrix(self, *args, **kwargs):
        return {"status": "OK", "rows": [{"elements": [element]}]}
    return distance_matrix


def test_travel_time_uses_googles_metres_and_seconds_not_its_display_text(client, monkeypatch):
    # Google rides 800 m in an hour; our Route is 3000 ft = 914.4 m -> 68.58 min.
    monkeypatch.setattr(googlemaps.Client, "distance_matrix", google_bicycling({
        "status": "OK",
        "distance": {"text": "800 m", "value": 800},
        "duration": {"text": "1 hour", "value": 3600},
    }))
    page = plan(client).get_data(as_text=True)
    assert "0.57" in page  # miles, from our own Route length
    assert "68.58" in page


def google_fails(error):
    def distance_matrix(self, *args, **kwargs):
        raise error
    return distance_matrix


@pytest.mark.parametrize("distance_matrix", [
    google_bicycling({"status": "ZERO_RESULTS"}),
    google_bicycling({"status": "NOT_FOUND"}),
    google_bicycling({"status": "OK", "distance": {"text": "1 m", "value": 0},
                      "duration": {"text": "1 min", "value": 0}}),
    google_fails(googlemaps.exceptions.ApiError("OVER_QUERY_LIMIT")),
    google_fails(googlemaps.exceptions.TransportError("connection reset")),
    google_fails(googlemaps.exceptions.Timeout()),
], ids=["zero-results", "not-found", "zero-distance", "api-error", "transport-error", "timeout"])
def test_route_is_still_shown_when_the_travel_time_lookup_fails(client, monkeypatch, distance_matrix):
    monkeypatch.setattr(googlemaps.Client, "distance_matrix", distance_matrix)
    response = plan(client)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "leaflet" in page.lower()
    assert "Distance (mi)" in page and "0.57" in page
    assert "Travel time (min)" in page and "unavailable" in page


def test_unknown_address_shows_a_friendly_message(client):
    response = plan(client, destination="Nowhere Lane 999")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "couldn&#39;t find" in page and "Nowhere Lane 999" in page
    assert "Distance (mi)" not in page


def test_unavailable_geocoder_shows_a_friendly_message(client):
    response = plan(client, destination="Google is down")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "couldn&#39;t look up" in page
    assert "Distance (mi)" not in page


def test_no_route_shows_a_friendly_message(serve):
    response = plan(serve(one_way_towards_washington_sq()))
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "No bike Route found" in page
    assert "Distance (mi)" not in page


def test_home_page_shows_a_base_map_without_street_data(client, monkeypatch):
    monkeypatch.setattr(geopandas, "read_file", no_file_access)
    response = client.get("/")
    assert response.status_code == 200
    assert b"leaflet" in response.data.lower()
    assert len(response.data) < 100_000


def test_serving_routes_reads_and_writes_no_street_data(client, monkeypatch):
    monkeypatch.setattr(geopandas, "read_file", no_file_access)
    monkeypatch.setattr(geopandas.GeoDataFrame, "to_file", no_file_access)
    monkeypatch.setattr(routing, "load_network", no_file_access)
    before = road_data_snapshot()
    for _ in range(100):
        assert plan(client).status_code == 200
    assert road_data_snapshot() == before


def no_file_access(*args, **kwargs):
    raise AssertionError("serving must not read or write street data files")


def road_data_snapshot():
    road_data = routing.ROOT / "road_data"
    return sorted((p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in road_data.iterdir())


def test_slightly_longer_protected_route_is_chosen_over_a_shorter_no_lane_route(serve):
    # 2640 ft protected (0.50 mi) against 2112 ft with no bike lane (0.40 mi).
    page = plan(serve(protected_detour_or_direct_no_lane(2112, 2640))).get_data(as_text=True)
    assert distance_mi(page) == 0.5


def test_much_shorter_no_lane_route_is_chosen_over_a_vastly_longer_protected_one(serve):
    # 2112 ft with no bike lane (0.40 mi) against 10560 ft protected (2.00 mi).
    page = plan(serve(protected_detour_or_direct_no_lane(2112, 10560))).get_data(as_text=True)
    assert distance_mi(page) == 0.4
