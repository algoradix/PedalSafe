"""A small fixture Street Network, used instead of the built NYC one, and a fake geocoder."""
import geopandas
import pytest
from shapely.geometry import LineString

from benchmark.places import PLACES
from scripts import routing
from scripts.geocoding import AddressNotFound, GeocoderUnavailable

WASHINGTON_SQ = PLACES["Washington Square Park, New York, NY"]
UNION_SQ = PLACES["Union Square, New York, NY"]
MIDWAY = (-73.9935, 40.7334)

ADDRESSES = {"Washington Square Park": WASHINGTON_SQ, "Union Square": UNION_SQ}


def fake_geocoder(address):
    """Stands in for GeoSearch: two known addresses, one that fails, the rest not found."""
    if address == "GeoSearch is down":
        raise GeocoderUnavailable("GeoSearch timed out")
    if address not in ADDRESSES:
        raise AddressNotFound(address)
    return ADDRESSES[address]


def _street(*points):
    return {
        "geometry": LineString(points), "trafdir": "TW", "bike_trafd": None,
        "bike_lane": "2", "rw_type": "1", "shape_leng": "1500",
    }


@pytest.fixture
def network_file(tmp_path):
    """A saved Street Network: Washington Square -> Midway -> Union Square, 1500 ft each."""
    segments = geopandas.GeoDataFrame(
        [_street(WASHINGTON_SQ, MIDWAY), _street(MIDWAY, UNION_SQ)], geometry="geometry"
    )
    path = tmp_path / "street_network.pickle"
    routing.save_network(routing.build_network(segments), path)
    return path
