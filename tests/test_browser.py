"""Browser tests: the real page in headless Chromium (pytest-playwright).

The app factory serves the page on a local port, on the fixture Street Network
with the fake geocoder. The browser may only reach that server: every other
request (GeoSearch, map tiles, CDNs) is aborted unless a test stubs it, so the
suite runs offline. Later address-entry tests stub GeoSearch with
`page.route("https://geosearch.planninglabs.nyc/v2/autocomplete**", ...)`.

Run them with `pytest -m browser`; skip them with `pytest -m "not browser"`.
One-off setup: `python -m playwright install chromium`.
"""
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
