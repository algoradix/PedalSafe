"""Browser tests: the real page in headless Chromium (pytest-playwright).

The app factory serves the page on a local port, on the fixture Street Network
with the fake geocoder. The browser may only reach that server: every other
request (GeoSearch, map tiles, CDNs) is aborted unless a test stubs it, so the
suite runs offline. Later address-entry tests stub GeoSearch with
`page.route("https://geosearch.planninglabs.nyc/v2/autocomplete**", ...)`.

Run them with `pytest -m browser`; skip them with `pytest -m "not browser"`.
One-off setup: `python -m playwright install chromium`.
"""
import json
import threading

import pytest
from playwright.sync_api import expect
from werkzeug.serving import make_server

from scripts import routing
from scripts.web import create_app

from tests.conftest import fake_geocoder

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
    expect(page.locator("body")).to_contain_text("Distance (mi): 0.57")
    expect(page.locator("body")).to_contain_text("≈ 3 min")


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


def _feature(label, source, layer, coordinates):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": coordinates},
        "properties": {"label": label, "source": source, "layer": layer},
    }


WASHINGTON_SQUARE_ADDRESS = _feature(
    "WASHINGTON SQUARE, New York, NY, USA", "nycpad", "venue", [-73.9976, 40.73089])
# What GeoSearch reverse really returns for a point in Jersey City.
UNITED_STATES = _feature(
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
