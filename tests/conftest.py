"""Load the web app (`main`) against a small fixture Street Network, not the built NYC one."""
import importlib
import sys

import geopandas
import pytest
from shapely.geometry import LineString

from benchmark.places import PLACES
from scripts import routing

WASHINGTON_SQ = PLACES["Washington Square Park, New York, NY"]
UNION_SQ = PLACES["Union Square, New York, NY"]
MIDWAY = (-73.9935, 40.7334)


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


@pytest.fixture
def load_main(monkeypatch):
    """Import `main` afresh, loading the Street Network from the given path at startup."""
    def load(network_path):
        monkeypatch.setattr(routing, "NETWORK_PATH", network_path)
        sys.modules.pop("main", None)
        return importlib.import_module("main")

    yield load
    sys.modules.pop("main", None)
