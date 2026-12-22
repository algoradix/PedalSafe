import pytest

from benchmark.fake_geocoder import fake_geocode
from benchmark.places import PLACES
from benchmark.server import DEFAULT_APP, load_app
from scripts import routing
from scripts.geocoding import AddressNotFound


def test_benchmark_places_geocode_to_their_fixed_coordinates():
    assert fake_geocode("Union Square, New York, NY") == (-73.98997, 40.735371)
    assert {address: fake_geocode(address) for address in PLACES} == PLACES


def test_other_addresses_are_not_found():
    with pytest.raises(AddressNotFound):
        fake_geocode("Nowhere, Atlantis")


def test_the_benchmark_serves_the_real_app_with_the_fake_geocoder(monkeypatch, network_file):
    monkeypatch.setattr(routing, "NETWORK_PATH", network_file)
    client = load_app(DEFAULT_APP).test_client()
    response = client.get("/", query_string={"origin": "Washington Square Park, New York, NY",
                                             "destination": "Union Square, New York, NY"})
    assert "<dt>Distance</dt>" in response.get_data(as_text=True)
