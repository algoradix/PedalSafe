"""Browser tests: the real page in headless Chromium (pytest-playwright).

The app factory serves the page on a local port, on the fixture Street Network
with the fake geocoder. The browser may only reach that server: every other
request (GeoSearch, map tiles, CDNs) is aborted unless a test stubs it, so the
suite runs offline. Address Suggestion tests stub the server's own
/suggestions and /places/<id> routes, which would call Google.

Run them with `pytest -m browser`; skip them with `pytest -m "not browser"`.
One-off setup: `python -m playwright install chromium`.
"""
import json
import threading
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect
from werkzeug.serving import make_server

from scripts import routing
from scripts.web import create_app

from tests.conftest import UNION_SQ, WASHINGTON_SQ, fake_geocoder

pytestmark = pytest.mark.browser

@pytest.fixture
def live_server(network_file):
    """The app on the fixture Street Network, served on a free local port."""
    app = create_app(routing.load_network(network_file), fake_geocoder)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join()


@pytest.fixture(autouse=True)
def offline(context, live_server):
    """Let the browser reach only the live server; tests add stubs on top."""
    def only_local(route):
        if route.request.url.startswith(live_server):
            route.continue_()
        else:
            route.abort()
    context.route("**/*", only_local)


def test_a_typed_address_is_planned_into_a_route(page, live_server):
    page.goto(live_server)
    page.get_by_label("Origin").fill("Washington Square Park")
    page.get_by_label("Destination").fill("Union Square")
    page.get_by_role("button", name="Generate map").click()

    expect(page).to_have_url(live_server + "/?origin=Washington+Square+Park&destination=Union+Square")
    expect(page.locator(".results")).to_contain_text("Distance 0.57 mi")
    expect(page.locator("body")).to_contain_text("≈ 3 min")


# --- Address Suggestions, from Google Places through this server (ADR 0003) ---
# The page asks /suggestions and /places/<id>; the tests stub both routes.

UNION_SQUARE_SUGGESTIONS = [
    "7 Union Square, New York, NY, USA",
    "15 Union Square, New York, NY, USA",
    "29 Union Square, New York, NY, USA",
]
HUSOS = "Huso's, Duane Street, New York, NY, USA"


def _json(route, body, status=200):
    route.fulfill(status=status, content_type="application/json", body=json.dumps(body))


@pytest.fixture
def places(page, live_server):
    """Suggestions stubbed to offer three Union Square addresses and Huso's (placed
    on Washington Square so the fixture Street Network reaches it). Returns the
    URLs the page asked for, under "suggestions" and "places"."""
    calls = {"suggestions": [], "places": []}

    def suggest(route):
        calls["suggestions"].append(route.request.url)
        if "q=HUSO" in route.request.url:
            found = [{"label": HUSOS, "name": "Huso's", "place_id": "huso",
                      "detail": "Duane Street, New York, NY, USA"}]
        else:
            found = [{"label": label, "name": label, "detail": "", "place_id": f"us{i}"}
                     for i, label in enumerate(UNION_SQUARE_SUGGESTIONS)]
        _json(route, found)

    def locate(route):
        calls["places"].append(route.request.url)
        lng, lat = WASHINGTON_SQ if "/places/huso" in route.request.url else UNION_SQ
        _json(route, {"lat": lat, "lng": lng})

    page.route(live_server + "/suggestions**", suggest)
    page.route(live_server + "/places/**", locate)
    return calls


def test_address_suggestions_appear_while_typing(page, live_server, places):
    page.goto(live_server)
    page.get_by_label("Destination").press_sequentially("union sq", delay=30)

    options = page.get_by_role("listbox").get_by_role("option")
    expect(options).to_have_text(UNION_SQUARE_SUGGESTIONS)
    assert len(places["suggestions"]) == 1, "requests are debounced while the rider types"
    assert "q=union+sq" in places["suggestions"][0]


def test_an_address_suggestion_can_be_picked_with_the_mouse(page, live_server, places):
    page.goto(live_server)
    destination = page.get_by_label("Destination")
    destination.press_sequentially("union sq")

    page.get_by_role("option", name="15 Union Square, New York, NY, USA").click()

    expect(destination).to_have_value("15 Union Square, New York, NY, USA")
    expect(page.get_by_role("listbox")).to_be_hidden()


def test_an_address_suggestion_can_be_picked_with_the_keyboard(page, live_server, places):
    page.goto(live_server)
    destination = page.get_by_label("Destination")
    destination.press_sequentially("union sq")
    expect(page.get_by_role("option")).to_have_count(3)

    destination.press("ArrowDown")
    destination.press("ArrowDown")
    expect(page.get_by_role("option", name="15 Union Square, New York, NY, USA")).to_have_attribute(
        "aria-selected", "true"
    )
    destination.press("Enter")

    expect(destination).to_have_value("15 Union Square, New York, NY, USA")
    expect(page.get_by_role("listbox")).to_be_hidden()
    expect(page).to_have_url(live_server + "/")  # picking with Enter doesn't submit the form


def test_escape_closes_the_address_suggestions(page, live_server, places):
    page.goto(live_server)
    origin = page.get_by_label("Origin")
    origin.press_sequentially("union sq")
    expect(page.get_by_role("option")).to_have_count(3)

    origin.press("Escape")

    expect(page.get_by_role("listbox")).to_be_hidden()
    expect(origin).to_have_value("union sq")


def test_one_session_runs_from_typing_to_the_pick(page, live_server, places):
    page.goto(live_server)
    page.get_by_label("Origin").press_sequentially("HUSO")
    page.get_by_role("option", name=HUSOS).click()
    expect(page.locator("#origin-at")).to_be_enabled()

    session = parse_qs(urlsplit(places["suggestions"][0]).query)["session"][0]
    assert parse_qs(urlsplit(places["places"][0]).query)["session"] == [session]


@pytest.mark.parametrize("failure", ["unreachable", "server error"])
def test_typing_and_planning_still_work_when_suggestions_fail(page, live_server, failure):
    def fail(route):
        if failure == "unreachable":
            route.abort()
        else:
            _json(route, [], status=503)

    page.route(live_server + "/suggestions**", fail)
    page.goto(live_server)
    page.get_by_label("Origin").press_sequentially("Washington Square Park")
    with page.expect_request(live_server + "/suggestions**"):
        page.get_by_label("Destination").press_sequentially("Union Square")

    expect(page.get_by_role("listbox")).to_be_hidden()
    expect(page.locator(".error")).to_have_count(0)
    page.get_by_role("button", name="Generate map").click()

    expect(page.locator(".results")).to_contain_text("Distance 0.57 mi")
    expect(page.locator(".error")).to_have_count(0)


def test_a_picked_place_is_routed_from_where_it_is(page, live_server, places):
    page.goto(live_server)
    origin = page.get_by_label("Origin")
    origin.press_sequentially("HUSO")
    page.get_by_role("option", name=HUSOS).click()
    expect(origin).to_have_value(HUSOS)
    expect(page.locator("#origin-at")).to_be_enabled()

    page.get_by_label("Destination").fill("Union Square")
    page.get_by_role("button", name="Generate map").click()

    # The fake geocoder doesn't know "Huso's": the pin alone locates the Origin.
    expect(page.locator(".results")).to_contain_text("Distance 0.57 mi")
    lng, lat = WASHINGTON_SQ
    assert f"origin_at={lat:.6f}%2C{lng:.6f}" in page.url


def test_a_place_whose_location_cant_be_found_is_left_unpinned(page, live_server, places):
    page.route(live_server + "/places/**", lambda route: _json(route, {}, status=503))
    page.goto(live_server)
    page.get_by_label("Origin").press_sequentially("union sq")
    page.get_by_role("option", name="7 Union Square, New York, NY, USA").click()
    page.get_by_label("Destination").fill("Washington Square Park")
    page.get_by_role("button", name="Generate map").click()

    expect(page.locator("body")).to_contain_text("couldn't find")
    assert "origin_at" not in page.url


def test_editing_a_picked_place_drops_its_pin(page, live_server, places):
    page.goto(live_server)
    origin = page.get_by_label("Origin")
    origin.press_sequentially("HUSO")
    page.get_by_role("option", name=HUSOS).click()
    expect(page.locator("#origin-at")).to_be_enabled()

    origin.fill("Washington Square Park")
    page.get_by_label("Destination").fill("Union Square")
    page.get_by_role("button", name="Generate map").click()

    expect(page).to_have_url(live_server + "/?origin=Washington+Square+Park&destination=Union+Square")


def test_swap_carries_each_pin_with_its_place(page, live_server, places):
    page.goto(live_server)
    page.get_by_label("Destination").press_sequentially("HUSO")
    page.get_by_role("option", name=HUSOS).click()
    expect(page.locator("#destination-at")).to_be_enabled()
    page.get_by_label("Origin").fill("Union Square")

    page.get_by_role("button", name="Swap Origin and Destination").click()
    page.get_by_role("button", name="Generate map").click()

    expect(page.locator(".results")).to_contain_text("Distance 0.57 mi")
    lng, lat = WASHINGTON_SQ
    assert f"origin_at={lat:.6f}%2C{lng:.6f}" in page.url
    assert "destination_at" not in page.url


def test_swap_exchanges_origin_and_destination_without_submitting(page, live_server):
    page.goto(live_server)
    page.get_by_label("Origin").fill("Washington Square Park")
    page.get_by_label("Destination").fill("Union Square")
    page.get_by_role("button", name="Swap Origin and Destination").click()

    expect(page.get_by_label("Origin")).to_have_value("Union Square")
    expect(page.get_by_label("Destination")).to_have_value("Washington Square Park")
    expect(page).to_have_url(live_server + "/")


GEOSEARCH_REVERSE = "https://geosearch.planninglabs.nyc/v2/reverse**"


def _stub_reverse(page, *features):
    """Answer GeoSearch reverse with the given features; return the requested URLs."""
    requests = []

    def answer(route):
        requests.append(route.request.url)
        route.fulfill(
            status=200,
            content_type="application/json",
            headers={"Access-Control-Allow-Origin": "*"},
            body=json.dumps({"type": "FeatureCollection", "features": list(features)}),
        )

    page.route(GEOSEARCH_REVERSE, answer)
    return requests


def _reverse_feature(label, source, layer, coordinates):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": coordinates},
        "properties": {"label": label, "source": source, "layer": layer},
    }


WASHINGTON_SQUARE_ADDRESS = _reverse_feature(
    "WASHINGTON SQUARE, New York, NY, USA", "nycpad", "venue", [-73.9976, 40.73089])
# What GeoSearch reverse really returns for a point in Jersey City.
UNITED_STATES = _reverse_feature(
    "United States", "whosonfirst", "country", [-113.26858, 45.964469])


def _rider_at(context, latitude, longitude):
    context.grant_permissions(["geolocation"])
    context.set_geolocation({"latitude": latitude, "longitude": longitude})


def test_use_my_location_fills_the_origin_with_the_nearest_address(page, context, live_server):
    _rider_at(context, 40.7308, -73.9973)
    requests = _stub_reverse(page, WASHINGTON_SQUARE_ADDRESS)
    page.goto(live_server)
    page.get_by_role("button", name="Use my location").click()

    expect(page.get_by_label("Origin")).to_have_value("WASHINGTON SQUARE, New York, NY, USA")
    assert "point.lat=40.7308" in requests[0] and "point.lon=-73.9973" in requests[0]


@pytest.mark.parametrize("reverse_features", [(UNITED_STATES,), ()], ids=["country", "nothing"])
def test_use_my_location_outside_nyc_says_so_and_leaves_the_origin(
        page, context, live_server, reverse_features):
    _rider_at(context, 40.7178, -74.0431)  # Jersey City
    _stub_reverse(page, *reverse_features)
    page.goto(live_server)
    page.get_by_label("Origin").fill("Union Square")
    page.get_by_role("button", name="Use my location").click()

    expect(page.get_by_role("status")).to_have_text("You're outside New York City")
    expect(page.get_by_label("Origin")).to_have_value("Union Square")


def test_use_my_location_when_permission_is_denied_hints_to_type_the_origin(page, live_server):
    requests = _stub_reverse(page, WASHINGTON_SQUARE_ADDRESS)
    page.goto(live_server)  # geolocation permission is not granted
    page.get_by_role("button", name="Use my location").click()

    expect(page.get_by_role("status")).to_have_text(
        "Location access is off. Type your Origin instead.")
    expect(page.get_by_label("Origin")).to_have_value("")
    assert requests == []


COULDNT_FIND_LOCATION = "Couldn't find your location. Type your Origin instead."


@pytest.mark.parametrize("failure", ["server error", "unreachable", "not JSON"])
def test_use_my_location_when_geosearch_fails_hints_to_type_the_origin(
        page, context, live_server, failure):
    def fail(route):
        if failure == "server error":
            route.fulfill(status=500, body="Internal Server Error")
        elif failure == "unreachable":
            route.abort()
        else:
            route.fulfill(status=200, content_type="text/html",
                          headers={"Access-Control-Allow-Origin": "*"}, body="<html>busy</html>")

    _rider_at(context, 40.7308, -73.9973)
    page.route(GEOSEARCH_REVERSE, fail)
    page.goto(live_server)
    page.get_by_role("button", name="Use my location").click()

    expect(page.get_by_role("status")).to_have_text(COULDNT_FIND_LOCATION)
    expect(page.get_by_label("Origin")).to_have_value("")


def test_use_my_location_without_browser_geolocation_hints_to_type_the_origin(page, live_server):
    # As on a page served over plain HTTP from another host: no navigator.geolocation.
    page.add_init_script("delete Navigator.prototype.geolocation;")
    page.goto(live_server)
    page.get_by_role("button", name="Use my location").click()

    expect(page.get_by_role("status")).to_have_text(COULDNT_FIND_LOCATION)
    expect(page.get_by_label("Origin")).to_have_value("")


DESKTOP ={"width": 1280, "height": 800}
PHONE = {"width": 375, "height": 667}
ROUTE_PAGE = "/?origin=Washington+Square+Park&destination=Union+Square"


def _box(locator):
    box = locator.bounding_box()
    assert box is not None, "element is not rendered"
    return box


def _within(inner, outer):
    return (inner["x"] >= outer["x"] - 0.5 and inner["y"] >= outer["y"] - 0.5
            and inner["x"] + inner["width"] <= outer["x"] + outer["width"] + 0.5
            and inner["y"] + inner["height"] <= outer["y"] + outer["height"] + 0.5)


def _panel_contents(page):
    """Everything the side panel holds: inputs, ⌖ and ⇅, results, legend, Safety Breakdown."""
    return [
        page.get_by_label("Origin"),
        page.get_by_label("Destination"),
        page.get_by_role("button", name="Use my location"),
        page.get_by_role("button", name="Swap Origin and Destination"),
        page.get_by_role("button", name="Generate map"),
        page.get_by_text("Distance", exact=True),
        page.get_by_text("Travel Time"),
        page.locator(".safety-breakdown"),
        page.locator(".legend"),
    ]


def test_on_desktop_the_map_fills_the_viewport_height_beside_the_panel(page, live_server):
    page.set_viewport_size(DESKTOP)
    page.goto(live_server + ROUTE_PAGE)

    panel = _box(page.get_by_role("complementary", name="Route planner"))
    route_map = _box(page.get_by_title("Route map"))

    assert route_map["y"] == 0 and route_map["height"] == DESKTOP["height"]
    assert route_map["x"] >= panel["x"] + panel["width"], "the map sits beside the panel"
    assert route_map["x"] + route_map["width"] == DESKTOP["width"]
    for item in _panel_contents(page):
        assert _within(_box(item), panel)


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_the_map_fills_its_whole_frame(page, live_server, viewport):
    page.set_viewport_size(viewport)
    page.goto(live_server + ROUTE_PAGE)

    frame = _box(page.get_by_title("Route map"))
    leaflet = page.frame_locator("[title='Route map']").locator(".folium-map")
    drawn = leaflet.bounding_box(timeout=5000)

    assert drawn is not None
    assert drawn == pytest.approx(frame, abs=1)  # to within a sub-pixel


@pytest.mark.parametrize("font", ['800 50px "Big Shoulders Display"', '400 16px "Atkinson Hyperlegible"',
                                  '700 16px "Atkinson Hyperlegible"'])
def test_the_page_fonts_are_served_by_the_app(page, live_server, font):
    """The layout is sized for these fonts, so it can't rely on the device having them."""
    page.goto(live_server + ROUTE_PAGE)

    assert page.evaluate("font => document.fonts.load(font).then(faces => faces.length)", font) > 0


def test_on_a_phone_the_panel_stacks_above_the_map_without_horizontal_overflow(page, live_server):
    page.set_viewport_size(PHONE)
    page.goto(live_server + ROUTE_PAGE)
    page.evaluate("document.fonts.ready.then(() => true)")

    panel = _box(page.get_by_role("complementary", name="Route planner"))
    route_map = _box(page.get_by_title("Route map"))

    assert panel["x"] == 0 and panel["width"] == PHONE["width"]
    assert route_map["x"] == 0 and route_map["width"] == PHONE["width"]
    assert route_map["y"] >= panel["y"] + panel["height"], "the map sits below the panel"
    assert route_map["height"] >= PHONE["height"] / 2, "the map stays usable"
    for item in _panel_contents(page):
        assert _within(_box(item), panel)
    page_width = page.evaluate("document.documentElement.scrollWidth")
    assert page_width <= PHONE["width"], "nothing overflows horizontally"


def test_the_page_scripts_log_nothing_on_load(page, live_server):
    """No leftover placeholder output. (Offline, the map's CDN assets fail to load;
    that noise comes from the map frame, not from the page's own scripts.)"""
    messages = []

    def from_page_scripts(message):
        if message.location["url"].startswith(live_server + "/static/"):
            messages.append(message.text)

    page.on("console", from_page_scripts)
    page.goto(live_server, wait_until="load")

    assert messages == []


def test_the_map_is_loaded_into_its_frame_from_a_blob_url(page, live_server):
    """MapLibre stalls in an about:srcdoc document, so the inline map page is
    reloaded from a blob: URL that still holds the Route. (Offline, Leaflet itself
    doesn't load, so the lines can't be checked as drawn.)"""
    page.goto(live_server + ROUTE_PAGE)
    frame = page.frame_locator("[title='Route map']")
    expect(frame.locator(".folium-map")).to_be_attached()
    assert page.frames[1].url.startswith("blob:" + live_server)
    assert "L.polyline" in page.frames[1].content()
