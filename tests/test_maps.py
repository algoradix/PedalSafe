from scripts.maps import route_map
from scripts.routing import LaneClass, Route, RouteSegment

# A short Route in lower Manhattan: two Class II Segments, points as (longitude, latitude).
NODES = [(-74.0100, 40.7050), (-74.0080, 40.7070), (-74.0060, 40.7100)]
ROUTE = Route(nodes=NODES, segments=[
    RouteSegment(geometry=NODES[:2], length_ft=900.0, lane_class=LaneClass.CLASS_II),
    RouteSegment(geometry=NODES[1:], length_ft=1200.0, lane_class=LaneClass.CLASS_II),
])


def test_route_map_draws_the_route_line():
    html = route_map(ROUTE)
    # Leaflet takes [lat, lng]; the Route's first point must appear in that order
    assert "[40.705, -74.01]" in html
    assert "L.polyline" in html


def test_route_map_is_fitted_to_the_route():
    html = route_map(ROUTE)
    assert "fitBounds" in html
    assert "[[40.705, -74.01], [40.71, -74.006]]" in html


def test_route_map_is_lightweight():
    assert len(route_map(ROUTE).encode()) < 100_000


def test_route_map_marks_the_origin_and_destination():
    html = route_map(ROUTE)
    assert "L.circleMarker(\n                [40.705, -74.01]" in html
    assert "L.circleMarker(\n                [40.71, -74.006]" in html
    assert "Origin" in html and "Destination" in html


def test_route_map_uses_a_keyless_light_basemap():
    html = route_map(ROUTE)
    assert "tiles.openfreemap.org/styles/positron" in html
    assert "api_key" not in html.lower() and "apikey" not in html.lower()


def test_route_map_refits_once_its_frame_has_its_size():
    html = route_map(ROUTE)
    assert 'addEventListener("load", refit)' in html
