"""The web app, built by the app factory around a small fixture Street Network.

Geocoding is a fake (a dict lookup). Travel Time is computed locally, so no
travel-time service is involved.
"""
import html
import json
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
    return client.post("/", data={"origin": origin, "destination": destination})


def test_route_page_shows_a_map_with_distance_and_travel_time(client):
    response = plan(client)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "leaflet" in page.lower()
    assert "Distance (mi)" in page and "0.57" in page  # 3000 ft of Segments
    # 3000 ft = 0.568 mi; at 10 mph that is 3.4 min, shown as about 3 minutes.
    assert "Travel Time" in page and "≈ 3 min" in page


def one_straight_street(length_ft):
    """Washington Square <-> Union Square as a single Segment of the given length."""
    return routing.build_network(geopandas.GeoDataFrame([{
        "geometry": LineString([WASHINGTON_SQ, UNION_SQ]), "trafdir": "TW", "bike_trafd": None,
        "bike_lane": "1", "rw_type": "1", "shape_leng": str(length_ft),
    }], geometry="geometry"))


@pytest.mark.parametrize("length_ft, travel_time", [
    (2640, "≈ 3 min"),    # 0.5 mi at 10 mph: 3 min exactly
    (5280, "≈ 6 min"),    # 1 mi
    (11088, "≈ 13 min"),  # 2.1 mi: 12.6 min rounds up
    (26400, "≈ 30 min"),  # 5 mi
])
def test_travel_time_grows_with_route_length_at_riding_speed(serve, length_ft, travel_time):
    page = plan(serve(one_straight_street(length_ft))).get_data(as_text=True)
    assert travel_time in page


def test_travel_time_is_shown_even_when_google_is_unreachable(client, monkeypatch):
    def unreachable(*args, **kwargs):
        raise googlemaps.exceptions.Timeout()
    monkeypatch.setattr(googlemaps.Client, "distance_matrix", unreachable)
    page = plan(client).get_data(as_text=True)
    assert "≈ 3 min" in page
    assert "unavailable" not in page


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


# --- Route display: Protection Level colours, legend and Safety Breakdown ---

def chain(*stretches):
    """Washington Square -> Union Square as consecutive two-way Segments, given as
    (bike_lane code or None, length in ft), with evenly spaced points between them."""
    n = len(stretches)
    points = [(WASHINGTON_SQ[0] + (UNION_SQ[0] - WASHINGTON_SQ[0]) * i / n,
               WASHINGTON_SQ[1] + (UNION_SQ[1] - WASHINGTON_SQ[1]) * i / n) for i in range(n + 1)]
    return routing.build_network(geopandas.GeoDataFrame([{
        "geometry": LineString([points[i], points[i + 1]]), "trafdir": "TW", "bike_trafd": None,
        "bike_lane": bike_lane, "rw_type": "1", "shape_leng": str(length_ft),
    } for i, (bike_lane, length_ft) in enumerate(stretches)], geometry="geometry"))


def drawn_lines(page):
    """The lines drawn on the page's map, as (colour, dashed, number of points)."""
    script = html.unescape(html.unescape(page))  # the map sits in a srcdoc, escaped twice
    lines = []
    for points, options in re.findall(r"L\.polyline\(\s*(\[\[.*?\]\]),\s*(\{.*?\})\s*\)", script, re.S):
        options = json.loads(options)
        lines.append((options["color"], bool(options.get("dashArray")), len(json.loads(points))))
    return lines


def route_page(serve, *stretches):
    return plan(serve(chain(*stretches))).get_data(as_text=True)


def test_consecutive_segments_at_the_same_protection_level_are_one_line(serve):
    page = route_page(serve, ("1", 1000), ("1", 1000), ("2", 1000))
    assert drawn_lines(page) == [("green", False, 3), ("blue", False, 2)]


@pytest.mark.parametrize("bike_lane, colour", [
    ("1", "green"), ("2", "blue"), ("3", "orange"), (None, "red"),
    ("4", "green"),                   # links are Protected
    ("5", "blue"), ("9", "blue"),     # I <-> II: Painted
    ("8", "orange"), ("10", "orange"),  # I <-> III: Shared
    ("6", "orange"), ("11", "orange"),  # II <-> III: Shared
])
def test_each_segment_is_coloured_by_its_lesser_protection(serve, bike_lane, colour):
    assert drawn_lines(route_page(serve, (bike_lane, 1000))) == [(colour, False, 2)]


def test_a_link_joins_the_protected_lines_around_it(serve):
    page = route_page(serve, ("1", 1000), ("4", 100), ("1", 1000))
    assert drawn_lines(page) == [("green", False, 4)]


def test_stairs_are_dashed_grey_and_apart_from_no_lane(serve):
    page = route_page(serve, (None, 1000), ("7", 100), (None, 1000))
    assert drawn_lines(page) == [("red", False, 2), ("grey", True, 2), ("red", False, 2)]


def legend_entries(page):
    """The page's legend, as (label, colour, dashed)."""
    return [(label.strip(), colour, line == "dashed") for line, colour, label in re.findall(
        r'class="swatch" style="border-top: 4px (solid|dashed) (\w+)"></span>([^<]+)</li>', page)]


def test_route_page_has_a_legend_of_every_protection_level_and_stairs(client):
    assert legend_entries(plan(client).get_data(as_text=True)) == [
        ("Protected", "green", False), ("Painted", "blue", False), ("Shared", "orange", False),
        ("No lane", "red", False), ("Stairs", "grey", True),
    ]


def safety_breakdown(page):
    match = re.search(r'class="safety-breakdown">([^<]*)<', page)
    return match and " ".join(match.group(1).split())


@pytest.mark.parametrize("stretches, breakdown", [
    ([("1", 620), ("2", 250), ("3", 80), (None, 50)],
     "Protected 62% · Painted 25% · Shared 8% · No lane 5%"),
    # most protected first, whatever the riding order; levels at 0% are left out
    ([(None, 300), ("1", 700)], "Protected 70% · No lane 30%"),
    # stairs count as No lane; links as Protected
    ([("1", 400), ("4", 100), ("7", 250), (None, 250)], "Protected 50% · No lane 50%"),
    # whole percentages still sum to 100
    ([("1", 1000), ("2", 1000), ("3", 1000)], "Protected 34% · Painted 33% · Shared 33%"),
    ([("2", 5), ("1", 990), ("3", 5)], "Protected 99% · Painted 1%"),
])
def test_route_page_shows_the_safety_breakdown_by_share_of_length(serve, stretches, breakdown):
    assert safety_breakdown(route_page(serve, *stretches)) == breakdown


def test_safety_breakdown_matches_the_colours_drawn(serve):
    page = route_page(serve, ("8", 600), ("5", 400))  # I->III and I->II transitions
    assert drawn_lines(page) == [("orange", False, 2), ("blue", False, 2)]
    assert safety_breakdown(page) == "Painted 40% · Shared 60%"
