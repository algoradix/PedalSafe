"""Routing at the routing-module seam: Segments in, Route out.

Fixtures are small hand-written street grids. Coordinates are (lng, lat);
a unit step is roughly a city block.
"""
import geopandas
import pytest
from shapely.geometry import LineString

from scripts.routing import LaneClass, build_network, load_network, plan_route, save_network

A, B, C, D = (0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)


def segment(*points, trafdir="TW", bike_trafd="", bike_lane="", rw_type="1", length=None):
    """One Segment as it appears in the source street data."""
    line = LineString(points)
    return {
        "geometry": line,
        "trafdir": trafdir,
        "bike_trafd": bike_trafd,
        "bike_lane": bike_lane,
        "rw_type": rw_type,
        "shape_leng": str(length if length is not None else line.length * 1000),
    }


def network(*segments):
    return build_network(geopandas.GeoDataFrame(list(segments), geometry="geometry"))


def route_nodes(net, origin, destination):
    return plan_route(net, origin, destination).nodes


def test_one_way_segment_is_never_traversed_against_traffic():
    # A -> B is a One-way Segment; the only legal way back is the long way round.
    net = network(
        segment(A, B, trafdir="FT"),
        segment(B, C),
        segment(C, D),
        segment(D, A),
    )
    assert route_nodes(net, A, B) == [A, B]
    assert route_nodes(net, B, A) == [B, C, D, A]


def test_segment_stored_against_traffic_is_traversable_only_in_its_true_direction():
    # Stored B -> A, but traffic runs against the stored order: A -> B.
    net = network(
        segment(B, A, trafdir="TF"),
        segment(B, C),
        segment(C, D),
        segment(D, A),
    )
    assert route_nodes(net, A, B) == [A, B]
    assert route_nodes(net, B, A) == [B, C, D, A]


def test_two_way_street_is_traversable_both_ways():
    net = network(segment(A, B, trafdir="TW"), segment(B, C), segment(C, D), segment(D, A))
    assert route_nodes(net, A, B) == [A, B]
    assert route_nodes(net, B, A) == [B, A]


def test_two_way_bike_lane_on_a_one_way_street_is_traversable_both_ways():
    net = network(
        segment(A, B, trafdir="FT", bike_trafd="TW", bike_lane="2"),
        segment(B, C),
        segment(C, D),
        segment(D, A),
    )
    assert route_nodes(net, A, B) == [A, B]
    assert route_nodes(net, B, A) == [B, A]


def test_ferry_segments_are_excluded():
    # A ferry (rw_type 14) runs straight from A to C; riders must use the streets.
    net = network(segment(A, B), segment(B, C), segment(A, C, rw_type="14"))
    assert route_nodes(net, A, C) == [A, B, C]


def stairs_or_no_lane_detour(stairs_ft, detour_ft):
    """A -> B: straight up a flight of Stairs, or round by a street with no bike lane."""
    E = (0.5, -1.0)
    return network(
        segment(A, B, bike_lane="7", length=stairs_ft),
        segment(A, E, length=detour_ft / 2),
        segment(E, B, length=detour_ft / 2),
    )


def test_stairs_are_avoided_when_they_save_little_distance():
    assert route_nodes(stairs_or_no_lane_detour(1000, 1200), A, B) != [A, B]


def test_stairs_are_taken_when_they_save_a_lot_of_distance():
    assert route_nodes(stairs_or_no_lane_detour(1000, 2000), A, B) == [A, B]


def test_segment_changing_lane_class_costs_between_its_two_classes():
    # A -> B begins Class I, ends Class III (1000 ft); the Class I detour is
    # dearer than an all-Class-I street but cheaper than an all-Class-III one.
    def net(detour_ft):
        E = (0.5, -1.0)
        return network(
            segment(A, B, bike_lane="8", length=1000),
            segment(A, E, bike_lane="1", length=detour_ft / 2),
            segment(E, B, bike_lane="1", length=detour_ft / 2),
        )
    assert route_nodes(net(1400), A, B) != [A, B]
    assert route_nodes(net(1600), A, B) == [A, B]


def test_route_takes_a_class_iii_street_over_a_longer_class_ii_detour():
    E = (0.5, -1.0)
    net = network(
        segment(A, B, bike_lane="3", length=1000),
        segment(A, E, bike_lane="2", length=1118),
        segment(E, B, bike_lane="2", length=1118),
    )
    assert route_nodes(net, A, B) == [A, B]


def test_points_resolve_to_the_nearest_network_points():
    net = network(segment(A, B), segment(B, C), segment(C, D), segment(D, A))
    # Just off the ends of Segments, and off-centre in both lng and lat.
    route = plan_route(net, (0.02, -0.03), (0.9, 1.2))
    assert route.nodes[0] == A
    assert route.nodes[-1] == C
    # Nearer D than A, even though much nearer A in longitude alone.
    assert plan_route(net, (-0.01, 0.6), B).nodes[0] == D


def test_nearest_network_point_is_nearest_in_metres_not_in_raw_degrees():
    # At New York's latitude a degree of longitude is ~76% of a degree of latitude.
    # EAST is 0.0010 deg of longitude away (~84 m); NORTH is 0.0009 deg of latitude
    # away (~100 m): nearer in raw degrees, but farther on the ground.
    here = (-74.0, 40.7)
    east, north = (-73.999, 40.7), (-74.0, 40.7009)
    net = network(segment(east, north))
    assert route_nodes(net, here, north) == [east, north]


def test_unreachable_destination_yields_no_route():
    island = ((5.0, 5.0), (6.0, 5.0))
    net = network(segment(A, B), segment(*island))
    assert plan_route(net, A, island[1]) is None


def test_route_length_is_the_length_of_its_segments():
    net = network(segment(A, B, length=300), segment(B, C, length=450))
    route = plan_route(net, A, C)
    assert route.nodes == [A, B, C]
    assert route.length_ft == 750


def test_saved_network_plans_the_same_routes(tmp_path):
    path = tmp_path / "street_network.pickle"
    save_network(network(segment(A, B, trafdir="FT"), segment(B, C), segment(C, D), segment(D, A)), path)
    loaded = load_network(path)
    assert route_nodes(loaded, B, A) == [B, C, D, A]


def test_loading_an_unbuilt_network_says_how_to_build_it(tmp_path):
    with pytest.raises(FileNotFoundError, match="python -m scripts.build_network"):
        load_network(tmp_path / "missing.pickle")


def test_route_knows_its_segments_in_riding_order():
    # Mixed Lane Classes, with a bend in the middle Segment; the last Segment is
    # stored against the riding direction (two-way street), so its geometry is
    # turned round to follow the Route.
    bend = (1.5, 0.5)
    net = network(
        segment(A, B, bike_lane="1", length=300),
        segment(B, bend, C, bike_lane="5", length=450),
        segment(D, C, length=200),
    )
    route = plan_route(net, A, D)
    assert [(s.geometry, s.length_ft, s.lane_class) for s in route.segments] == [
        ([A, B], 300, LaneClass.CLASS_I),
        ([B, bend, C], 450, LaneClass.BEGINS_I_ENDS_II),
        ([C, D], 200, None),
    ]
    assert route.length_ft == 950
