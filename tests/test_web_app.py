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


def plan(client, origin="Washington Square Park", destination="Union Square"):
    return client.get("/", query_string={"origin": origin, "destination": destination})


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


def test_a_route_lives_at_a_shareable_url_of_the_two_addresses(client):
    response = client.get("/?origin=Washington+Square+Park&destination=Union+Square")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Distance (mi)" in page and "0.57" in page
    # The form is filled with the Route's addresses, so re-submitting keeps the URL.
    assert 'value="Washington Square Park"' in page and 'value="Union Square"' in page


def test_the_form_submits_only_the_two_addresses_by_get(client):
    page = client.get("/").get_data(as_text=True)
    form = page[page.index("<form"):page.index("</form>")]
    assert 'method="get"' in form
    assert sorted(re.findall(r'\bname="([^"]+)"', form)) == ["destination", "origin"]


@pytest.mark.parametrize("query, missing, kept, message", [
    ({"origin": "Washington Square Park"}, "destination", "Washington Square Park",
     "Please enter a Destination"),
    ({"destination": "Union Square"}, "origin", "Union Square", "Please enter an Origin"),
    ({"origin": "Washington Square Park", "destination": "  "}, "destination",
     "Washington Square Park", "Please enter a Destination"),
], ids=["no-destination", "no-origin", "blank-destination"])
def test_a_url_with_one_address_reshows_the_form_with_the_missing_field_flagged(
        client, query, missing, kept, message):
    response = client.get("/", query_string=query)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Distance (mi)" not in page
    assert f'value="{kept}"' in page
    assert message in page
    flagged = re.findall(r'<input\b[^>]*\baria-invalid="true"[^>]*>', page)
    assert len(flagged) == 1 and f'id="{missing}"' in flagged[0]


def test_planning_a_route_by_post_is_not_accepted(client):
    response = client.post("/", data={"origin": "Washington Square Park", "destination": "Union Square"})
    assert response.status_code == 405


def test_home_page_shows_a_base_map_without_street_data(client, monkeypatch):
    monkeypatch.setattr(geopandas, "read_file", no_file_access)
    response = client.get("/")
    assert response.status_code == 200
    assert b"Distance (mi)" not in response.data
    assert b"aria-invalid" not in response.data  # a fresh visit flags nothing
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
