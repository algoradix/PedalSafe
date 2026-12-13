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

    @property
    def parts(self):
        """The Lane Classes this one is made of: the two a Segment changes
        between partway, or else just itself."""
        return _CHANGES.get(self, (self,))


_CHANGES = {
    LaneClass.BEGINS_I_ENDS_II: (LaneClass.CLASS_I, LaneClass.CLASS_II),
    LaneClass.BEGINS_II_ENDS_I: (LaneClass.CLASS_II, LaneClass.CLASS_I),
    LaneClass.BEGINS_I_ENDS_III: (LaneClass.CLASS_I, LaneClass.CLASS_III),
    LaneClass.BEGINS_III_ENDS_I: (LaneClass.CLASS_III, LaneClass.CLASS_I),
    LaneClass.BEGINS_II_ENDS_III: (LaneClass.CLASS_II, LaneClass.CLASS_III),
    LaneClass.BEGINS_III_ENDS_II: (LaneClass.CLASS_III, LaneClass.CLASS_II),
}


# Route choice: each Segment costs its Safety Cost, i.e. its length times the
# Safety Penalty of its Lane Class (lower is preferred). This is the one table
# to tune the trade-off between protection and distance. A Segment that
# changes Lane Class partway takes the average of its two classes.
PENALTY_CLASS_I = 1.0
PENALTY_CLASS_II = 1.5
PENALTY_CLASS_III = 2.0
PENALTY_NO_LANE = 3.0
PENALTY_LINK = 1.0
PENALTY_STAIRS = 4.0
_PENALTY = {
    LaneClass.CLASS_I: PENALTY_CLASS_I,
    LaneClass.CLASS_II: PENALTY_CLASS_II,
    LaneClass.CLASS_III: PENALTY_CLASS_III,
    LaneClass.LINK: PENALTY_LINK,
    LaneClass.STAIRS: PENALTY_STAIRS,
}
SAFETY_PENALTY = {
    None: PENALTY_NO_LANE,
    **{lane_class: sum(_PENALTY[part] for part in lane_class.parts) / len(lane_class.parts)
       for lane_class in LaneClass},
}

# Edge attributes in the Street Network graph.
SAFETY_COST = "safety_cost"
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
    segments[LENGTH_FT] = segments["shape_leng"].astype(float)
    segments[LANE_CLASS] = segments["bike_lane"].map(_lane_class)
    segments[SAFETY_COST] = segments[LENGTH_FT] * segments[LANE_CLASS].map(SAFETY_PENALTY.get)
    graph = momepy.gdf_to_nx(
        segments[["geometry", "one_way", SAFETY_COST, LENGTH_FT, LANE_CLASS]],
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
        nodes = nx.shortest_path(network.graph, origin, destination, weight=SAFETY_COST)
    except nx.NetworkXNoPath:
        return None
    return Route(nodes=nodes, segments=_segments(network.graph, nodes))


def _segments(graph, nodes):
    # Between consecutive nodes, the Segment ridden is the cheapest one, as in routing.
    ridden = []
    for u, v in zip(nodes, nodes[1:]):
        segment = min(graph[u][v].values(), key=lambda attributes: attributes[SAFETY_COST])
        coords = list(segment[COORDS])
        if coords[0] != u:  # a two-way Segment ridden against its stored order
            coords.reverse()
        ridden.append(RouteSegment(geometry=coords, length_ft=segment[LENGTH_FT],
                                   lane_class=segment[LANE_CLASS]))
    return ridden
