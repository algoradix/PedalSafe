"""The Street Network and Route planning.

`build_network(segments)` turns source Segments into a routable StreetNetwork;
`plan_route(network, origin_lnglat, destination_lnglat)` finds the Route.
"""
import math
import pickle
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import momepy
import networkx as nx
import numpy
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent.parent
SOURCE_PATH = ROOT / "road_data" / "nyc_road_data.geojson"
NETWORK_PATH = ROOT / "road_data" / "street_network.pickle"  # written by the build command
BUILD_COMMAND = "python -m scripts.build_network"

FERRY = "14"  # rw_type of ferry routes, which are not ridden


class LaneClass(Enum):
    """A Segment's Lane Class, valued by its bike_lane code in the source data.

    A Segment with no bike lane has no Lane Class (None).
    """
    CLASS_I = "1"
    CLASS_II = "2"
    CLASS_III = "3"
    LINK = "4"
    STAIRS = "7"
    BEGINS_I_ENDS_II = "5"
    BEGINS_II_ENDS_I = "9"
    BEGINS_I_ENDS_III = "8"
    BEGINS_III_ENDS_I = "10"
    BEGINS_II_ENDS_III = "6"
    BEGINS_III_ENDS_II = "11"


# Route choice: each Segment costs the priority of its Lane Class (lower is
# preferred), regardless of length. bike_lane codes in the source data:
#   1 Class I   2 Class II   3 Class III   4 Link   7 Stairs
#   5 begins I, ends II    9 begins II, ends I
#   8 begins I, ends III   10 begins III, ends I
#   6 begins II, ends III  11 begins III, ends II
LANE_CLASS_PRIORITY = {
    "1": 1,
    "7": 2, "4": 2,
    "5": 3, "9": 3,
    "2": 4,
    "8": 5, "10": 5,
    "6": 6, "11": 6,
    "3": 7,
}
NO_LANE_PRIORITY = 8

# Edge attributes in the Street Network graph.
PRIORITY = "bike_lane_weight"
LENGTH_FT = "shape_leng_float"
LANE_CLASS = "lane_class"
COORDS = "coords"  # the Segment's points as (lng, lat), in stored (traffic) order


@dataclass
class StreetNetwork:
    graph: nx.MultiDiGraph
    points: list  # network points as (lng, lat), indexed by `index`
    index: cKDTree  # over the points in local planar coordinates, see `_planar`
    lng_scale: float = 1.0  # cos(reference latitude): shrinks longitude to ground distance

    def nearest_point(self, lnglat):
        _, i = self.index.query(_planar([lnglat], self.lng_scale)[0])
        return self.points[i]


def _planar(lnglats, lng_scale):
    """(lng, lat) -> coordinates in which Euclidean distance is proportional to
    ground distance near the reference latitude (equirectangular projection)."""
    xy = numpy.array(lnglats, dtype=float)
    xy[:, 0] *= lng_scale
    return xy


@dataclass(frozen=True)
class RouteSegment:
    """One Segment of a Route, as ridden."""
    geometry: list  # points as (lng, lat), in riding order
    length_ft: float
    lane_class: "LaneClass | None"


@dataclass
class Route:
    nodes: list  # network points from Origin to Destination, as (lng, lat)
    segments: list  # RouteSegments in riding order

    @property
    def length_ft(self):
        return sum(segment.length_ft for segment in self.segments)


def build_network(segments):
    """Segments (a GeoDataFrame in the source street data's schema) -> StreetNetwork."""
    segments = segments[segments["rw_type"] != FERRY]
    segments = segments.explode(index_parts=False, ignore_index=True)
    # Orient Segments stored against traffic (TF) in their direction of travel,
    # so a directed edge follows the stored coordinate order.
    against = segments["trafdir"] == "TF"
    segments.loc[against, "geometry"] = segments.loc[against, "geometry"].reverse()
    segments["one_way"] = ~((segments["bike_trafd"] == "TW") | (segments["trafdir"] == "TW"))
    segments[PRIORITY] = segments["bike_lane"].map(LANE_CLASS_PRIORITY).fillna(NO_LANE_PRIORITY).astype(int)
    segments[LENGTH_FT] = segments["shape_leng"].astype(float)
    segments[LANE_CLASS] = segments["bike_lane"].map(_lane_class)
    graph = momepy.gdf_to_nx(
        segments[["geometry", "one_way", PRIORITY, LENGTH_FT, LANE_CLASS]],
        approach="primal", directed=True, multigraph=True, oneway_column="one_way",
    )
    # Keep only what routing needs, so the saved network stays small in memory.
    for _, _, attributes in graph.edges(data=True):
        attributes[COORDS] = tuple(attributes["geometry"].coords)
        for unused in ("geometry", "mm_len", "one_way"):
            attributes.pop(unused, None)
    points = list(graph.nodes)
    reference_lat = (min(lat for _, lat in points) + max(lat for _, lat in points)) / 2
    lng_scale = math.cos(math.radians(reference_lat))
    return StreetNetwork(graph=graph, points=points, index=cKDTree(_planar(points, lng_scale)),
                         lng_scale=lng_scale)


def _lane_class(bike_lane):
    try:
        return LaneClass(bike_lane)
    except ValueError:
        return None


def save_network(network, path):
    with open(path, "wb") as f:
        pickle.dump(network, f, protocol=pickle.HIGHEST_PROTOCOL)


def load_network(path):
    """Load a Street Network saved by the build command."""
    try:
        with open(path, "rb") as f:
            return pickle.load(f)
    except FileNotFoundError:
        raise FileNotFoundError(
            f"Street Network not built: {path} is missing. "
            f"Build it first with `{BUILD_COMMAND}`."
        ) from None


def plan_route(network, origin_lnglat, destination_lnglat):
    origin = network.nearest_point(origin_lnglat)
    destination = network.nearest_point(destination_lnglat)
    try:
        nodes = nx.shortest_path(network.graph, origin, destination, weight=PRIORITY)
    except nx.NetworkXNoPath:
        return None
    return Route(nodes=nodes, segments=_segments(network.graph, nodes))


def _segments(graph, nodes):
    # Between consecutive nodes, the Segment ridden is the cheapest one, as in routing.
    ridden = []
    for u, v in zip(nodes, nodes[1:]):
        segment = min(graph[u][v].values(), key=lambda attributes: attributes[PRIORITY])
        coords = list(segment[COORDS])
        if coords[0] != u:  # a two-way Segment ridden against its stored order
            coords.reverse()
        ridden.append(RouteSegment(geometry=coords, length_ft=segment[LENGTH_FT],
                                   lane_class=segment[LANE_CLASS]))
    return ridden
