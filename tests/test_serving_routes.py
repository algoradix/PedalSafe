"""Serving Routes from the Street Network loaded at startup.

Google is stubbed on googlemaps.Client (as in the benchmark), and the app loads
the small fixture Street Network from conftest.py.
"""
from pathlib import Path

import geopandas
import pytest

from benchmark.fake_google import stubbed_google
from scripts import routing

ROOT = Path(__file__).resolve().parent.parent
FAKE_KEY = "AIza" + "x" * 35


@pytest.fixture
def client(monkeypatch, load_main, network_file):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", FAKE_KEY)
    app = load_main(network_file).app
    with stubbed_google():
        yield app.test_client()


def plan(client, origin="Washington Square Park, New York, NY", destination="Union Square, New York, NY"):
    return client.post("/", data={"origin": origin, "destination": destination})


def road_data_snapshot():
    return sorted((p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in (ROOT / "road_data").iterdir())


def test_app_does_not_start_without_a_built_network(load_main, tmp_path):
    with pytest.raises(FileNotFoundError, match="python -m scripts.build_network"):
        load_main(tmp_path / "missing.pickle")


def test_route_page_shows_the_route_with_distance_and_time(client):
    response = plan(client)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "leaflet" in page.lower()
    assert "0.57" in page  # 3000 ft of Segments, in miles


def test_serving_routes_reads_and_writes_no_street_data(client, monkeypatch):
    def no_file_access(*args, **kwargs):
        raise AssertionError("a request must not read or write street data files")

    monkeypatch.setattr(geopandas, "read_file", no_file_access)
    monkeypatch.setattr(geopandas.GeoDataFrame, "to_file", no_file_access)
    monkeypatch.setattr(routing, "load_network", no_file_access)
    before = road_data_snapshot()
    for _ in range(100):
        assert plan(client).status_code == 200
    assert road_data_snapshot() == before
