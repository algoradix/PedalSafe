import geopandas
import pytest


@pytest.fixture
def client(monkeypatch, load_main, network_file):
    app = load_main(network_file).app

    def no_street_data(*args, **kwargs):
        raise AssertionError("home page must not read street data")

    monkeypatch.setattr(geopandas, "read_file", no_street_data)
    return app.test_client()


def test_home_page_shows_a_base_map_without_street_data(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"leaflet" in response.data.lower()
    assert len(response.data) < 100_000
