"""The web app, built by the app factory around a small fixture Street Network.

Geocoding is a fake (a dict lookup). Travel Time is computed locally, so no
travel-time service is involved.
"""
import html
from html.parser import HTMLParser
import json
import re

import geopandas
import pytest
from shapely.geometry import LineString

from scripts import routing
from scripts.geocoding import GeocoderUnavailable
from scripts.web import create_app

from tests.conftest import MIDWAY, UNION_SQ, WASHINGTON_SQ, fake_geocoder


@pytest.fixture
def serve():
    """Test client for the app on a given Street Network."""
    return lambda network: create_app(network, fake_geocoder).test_client()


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


def results(page):
    """The Route's results as shown to the rider: [(term, value)], in page order."""
    block = re.search(r'<dl class="results">(.*?)</dl>', page, re.DOTALL)
    if not block:
        return []
    pairs = re.findall(r"<dt>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", block.group(1), re.DOTALL)
    return [(html.unescape(term).strip(), " ".join(html.unescape(value).split()))
            for term, value in pairs]


def distance_mi(page):
    """The Route distance shown to the rider."""
    return float(re.fullmatch(r"([\d.]+) mi", dict(results(page))["Distance"]).group(1))


def plan(client, origin="Washington Square Park", destination="Union Square"):
    return client.get("/", query_string={"origin": origin, "destination": destination})


def test_route_page_shows_a_map_with_distance_and_travel_time(client):
    response = plan(client)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "leaflet" in page.lower()
    assert distance_mi(page) == 0.57  # 3000 ft of Segments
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


def test_results_read_origin_destination_distance_travel_time_and_safety_breakdown(client):
    page = plan(client).get_data(as_text=True)
    assert results(page) == [
        ("Origin", "Washington Square Park"),
        ("Destination", "Union Square"),
        ("Distance", "0.57 mi"),
        ("Travel Time", "≈ 3 min"),
        ("Safety Breakdown", "Painted 100%"),
    ]


def test_unknown_address_shows_a_friendly_message(client):
    response = plan(client, destination="Nowhere Lane 999")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "couldn&#39;t find" in page and "Nowhere Lane 999" in page
    assert results(page) == []


def test_unavailable_geocoder_shows_a_friendly_message(client):
    response = plan(client, destination="GeoSearch is down")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "couldn&#39;t look up" in page
    assert results(page) == []


def test_no_route_shows_a_friendly_message(serve):
    response = plan(serve(one_way_towards_washington_sq()))
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "No bike Route found" in page
    assert results(page) == []


def test_a_route_lives_at_a_shareable_url_of_the_two_addresses(client):
    response = client.get("/?origin=Washington+Square+Park&destination=Union+Square")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert distance_mi(page) == 0.57
    # The form is filled with the Route's addresses, so re-submitting keeps the URL.
    assert 'value="Washington Square Park"' in page and 'value="Union Square"' in page


def test_the_form_submits_only_the_two_addresses_by_get(client):
    """Each address also has a place pin, but it's disabled (so not sent) until a
    suggested place is picked."""
    page = client.get("/").get_data(as_text=True)
    form = page[page.index("<form"):page.index("</form>")]
    assert 'method="get"' in form
    inputs = re.findall(r"<input\b[^>]*>", form, re.S)
    sent = [re.search(r'\bname="([^"]+)"', tag).group(1) for tag in inputs
            if "name=" in tag and not re.search(r"\sdisabled\b", tag)]
    assert sorted(sent) == ["destination", "origin"]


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
    assert results(page) == []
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
    assert results(response.get_data(as_text=True)) == []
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


def test_slightly_longer_protected_route_is_chosen_over_a_shorter_no_lane_route(serve):
    # 2640 ft protected (0.50 mi) against 2112 ft with no bike lane (0.40 mi).
    page = plan(serve(protected_detour_or_direct_no_lane(2112, 2640))).get_data(as_text=True)
    assert distance_mi(page) == 0.5


def test_much_shorter_no_lane_route_is_chosen_over_a_vastly_longer_protected_one(serve):
    # 2112 ft with no bike lane (0.40 mi) against 10560 ft protected (2.00 mi).
    page = plan(serve(protected_detour_or_direct_no_lane(2112, 10560))).get_data(as_text=True)
    assert distance_mi(page) == 0.4


# --- Picked places: a pinned point instead of looking the name up ---

def as_pin(point):
    lng, lat = point
    return f"{lat},{lng}"


def test_a_picked_place_is_routed_from_its_pinned_point_not_its_name(client):
    # "Huso's" is unknown to the (fake) geocoder: only the pins locate the Route.
    response = client.get("/", query_string={
        "origin": "Huso's, Duane Street, Tribeca", "origin_at": as_pin(WASHINGTON_SQ),
        "destination": "Some café", "destination_at": as_pin(UNION_SQ)})
    page = response.get_data(as_text=True)
    assert ("Distance", "0.57 mi") in results(page)
    assert ("Origin", "Huso's, Duane Street, Tribeca") in results(page)


def test_the_pins_are_kept_in_the_form_so_the_route_can_be_replanned(client):
    page = client.get("/", query_string={
        "origin": "Huso's", "origin_at": as_pin(WASHINGTON_SQ),
        "destination": "Union Square"}).get_data(as_text=True)
    assert f'name="origin_at" id="origin-at" value="{as_pin(WASHINGTON_SQ)}"' in html.unescape(page)
    assert re.search(r'name="destination_at" id="destination-at" value=""\s+disabled', page)


@pytest.mark.parametrize("pin", ["", "nonsense", "40.7", "34.05,-118.24", "nan,nan"],
                         ids=["empty", "garbled", "one-number", "outside-nyc", "nan"])
def test_a_missing_or_bad_pin_falls_back_to_looking_up_the_address(client, pin):
    page = client.get("/", query_string={
        "origin": "Washington Square Park", "origin_at": pin,
        "destination": "Union Square"}).get_data(as_text=True)
    assert ("Distance", "0.57 mi") in results(page)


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
    script = html.unescape(page)  # the map sits in an escaped srcdoc
    lines = []
    for points, options in re.findall(r"L\.polyline\(\s*(\[\[.*?\]\]),\s*(\{.*?\})\s*\)", script, re.S):
        options = json.loads(options)
        lines.append((options["color"], bool(options.get("dashArray")), len(json.loads(points))))
    return lines


def route_page(serve, *stretches):
    return plan(serve(chain(*stretches))).get_data(as_text=True)


def test_consecutive_segments_at_the_same_protection_level_are_one_line(serve):
    page = route_page(serve, ("1", 1000), ("1", 1000), ("2", 1000))
    assert drawn_lines(page) == [("#16a34a", False, 3), ("#2563eb", False, 2)]


@pytest.mark.parametrize("bike_lane, colour", [
    ("1", "#16a34a"), ("2", "#2563eb"), ("3", "#f59e0b"), (None, "#dc2626"),
    ("4", "#16a34a"),                   # Links are Protected
    ("5", "#2563eb"), ("9", "#2563eb"),     # I <-> II: Painted
    ("8", "#f59e0b"), ("10", "#f59e0b"),  # I <-> III: Shared
    ("6", "#f59e0b"), ("11", "#f59e0b"),  # II <-> III: Shared
])
def test_each_segment_is_coloured_by_its_lesser_protection(serve, bike_lane, colour):
    assert drawn_lines(route_page(serve, (bike_lane, 1000))) == [(colour, False, 2)]


def test_a_Link_joins_the_protected_lines_around_it(serve):
    page = route_page(serve, ("1", 1000), ("4", 100), ("1", 1000))
    assert drawn_lines(page) == [("#16a34a", False, 4)]


def test_stairs_are_dotted_slate_and_apart_from_no_lane(serve):
    page = route_page(serve, (None, 1000), ("7", 100), (None, 1000))
    assert drawn_lines(page) == [("#dc2626", False, 2), ("#64748b", True, 2), ("#dc2626", False, 2)]


def legend_entries(page):
    """The page's legend, as (label, colour, dashed)."""
    return [(label.strip(), colour, line == "dashed") for line, colour, label in re.findall(
        r'class="swatch" style="border-top: 4px (solid|dashed) (#?\w+)"></span>([^<]+)</li>', page)]


def test_route_page_has_a_legend_of_every_protection_level_and_stairs(client):
    assert legend_entries(plan(client).get_data(as_text=True)) == [
        ("Protected", "#16a34a", False), ("Painted", "#2563eb", False), ("Shared", "#f59e0b", False),
        ("No lane", "#dc2626", False), ("Stairs", "#64748b", True),
    ]


def safety_breakdown(page):
    match = re.search(r'class="safety-breakdown">([^<]*)<', page)
    return match and " ".join(match.group(1).split())


@pytest.mark.parametrize("stretches, breakdown", [
    ([("1", 620), ("2", 250), ("3", 80), (None, 50)],
     "Protected 62% · Painted 25% · Shared 8% · No lane 5%"),
    # most protected first, whatever the riding order; levels at 0% are left out
    ([(None, 300), ("1", 700)], "Protected 70% · No lane 30%"),
    # Stairs count as No lane; Links as Protected
    ([("1", 400), ("4", 100), ("7", 250), (None, 250)], "Protected 50% · No lane 50%"),
    # whole percentages still sum to 100
    ([("1", 1000), ("2", 1000), ("3", 1000)], "Protected 34% · Painted 33% · Shared 33%"),
    ([("2", 5), ("1", 990), ("3", 5)], "Protected 99% · Painted 1%"),
])
def test_route_page_shows_the_safety_breakdown_by_share_of_length(serve, stretches, breakdown):
    assert safety_breakdown(route_page(serve, *stretches)) == breakdown


def test_safety_breakdown_matches_the_colours_drawn(serve):
    page = route_page(serve, ("8", 600), ("5", 400))  # I->III and I->II transitions
    assert drawn_lines(page) == [("#f59e0b", False, 2), ("#2563eb", False, 2)]
    assert safety_breakdown(page) == "Painted 40% · Shared 60%"


# --- Page layout ---

class _DuplicateAttributes(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        names = [name for name, _ in attrs]
        self.found += [(tag, name) for name in set(names) if names.count(name) > 1]


@pytest.mark.parametrize("url", ["/", "/?origin=Washington+Square+Park&destination=Union+Square",
                                 "/?origin=Washington+Square+Park"])
def test_no_element_repeats_an_attribute(client, url):
    """A repeated attribute is invalid HTML: browsers silently drop all but the first."""
    parser = _DuplicateAttributes()
    parser.feed(client.get(url).get_data(as_text=True))
    assert parser.found == []


# --- Address Suggestions, served from this server so the key stays here (ADR 0003) ---

class FakePlaces:
    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def suggest(self, text, session=None):
        self.calls.append(("suggest", text, session))
        if self.fail:
            raise GeocoderUnavailable("Google is down")
        return [{"label": "Huso's, Duane Street", "name": "Huso's",
                 "detail": "Duane Street", "place_id": "huso"}]

    def locate(self, place_id, session=None):
        self.calls.append(("locate", place_id, session))
        if self.fail:
            raise GeocoderUnavailable("Google is down")
        if place_id != "huso":
            raise LookupError(place_id)
        return WASHINGTON_SQ


@pytest.fixture
def places_client(network_file):
    places = FakePlaces()
    return create_app(routing.load_network(network_file), fake_geocoder, places).test_client(), places


def test_suggestions_are_served_as_json_in_the_riders_session(places_client):
    client, places = places_client
    response = client.get("/suggestions", query_string={"q": "huso", "session": "s1"})
    assert response.json == [{"label": "Huso's, Duane Street", "name": "Huso's",
                              "detail": "Duane Street", "place_id": "huso"}]
    assert places.calls == [("suggest", "huso", "s1")]


@pytest.mark.parametrize("text", ["", "hu", "x" * 201])
def test_too_short_or_long_text_gets_no_suggestions_and_no_call(places_client, text):
    client, places = places_client
    assert client.get("/suggestions", query_string={"q": text}).json == []
    assert places.calls == []


def test_a_picked_place_is_located(places_client):
    client, places = places_client
    lng, lat = WASHINGTON_SQ
    assert client.get("/places/huso?session=s1").json == {"lat": lat, "lng": lng}
    assert places.calls == [("locate", "huso", "s1")]
    assert client.get("/places/nope").status_code == 404


def test_a_failing_places_service_answers_503(network_file):
    client = create_app(routing.load_network(network_file), fake_geocoder,
                        FakePlaces(fail=True)).test_client()
    assert client.get("/suggestions?q=huso").status_code == 503
    assert client.get("/places/huso").status_code == 503


def test_without_a_places_service_there_are_no_suggestions(client):
    assert client.get("/suggestions?q=huso").json == []
    assert client.get("/places/huso").status_code == 404
