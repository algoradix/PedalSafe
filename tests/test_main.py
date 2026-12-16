"""The production app in main.py: the built Street Network, geocoded with NYC GeoSearch."""
import importlib
import io
import json
import sys
import urllib.parse
import urllib.request

from scripts import routing

from tests.conftest import UNION_SQ, WASHINGTON_SQ

GEOSEARCH = {"Washington Square Park": WASHINGTON_SQ, "Union Square": UNION_SQ}


def fake_geosearch(request, timeout=None):
    """Stubbed HTTP: GeoSearch's reply for the two known addresses."""
    url = getattr(request, "full_url", request)
    text = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["text"][0]
    lng, lat = GEOSEARCH[text]
    reply = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lng, lat]},
         "properties": {"label": text.upper()}}]}
    return io.BytesIO(json.dumps(reply).encode())


def test_the_app_starts_and_plans_a_route_with_no_api_key(monkeypatch, network_file):
    monkeypatch.delenv("PEDALSAFE_GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr(routing, "NETWORK_PATH", network_file)
    monkeypatch.setattr(urllib.request, "urlopen", fake_geosearch)
    monkeypatch.delitem(sys.modules, "main", raising=False)

    app = importlib.import_module("main").app
    response = app.test_client().get(
        "/", query_string={"origin": "Washington Square Park", "destination": "Union Square"})

    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "<dd>0.57 mi</dd>" in page
