from scripts.maps import route_map

# A short Route in lower Manhattan, as (longitude, latitude) Nodes.
ROUTE = [(-74.0100, 40.7050), (-74.0080, 40.7070), (-74.0060, 40.7100)]


def test_route_map_draws_the_route_line():
    html = route_map(ROUTE)
    # Leaflet takes [lat, lng]; the Route's first Node must appear in that order
    assert "[40.705, -74.01]" in html
    assert "L.polyline" in html


def test_route_map_is_fitted_to_the_route():
    html = route_map(ROUTE)
    assert "fitBounds" in html
    assert "[[40.705, -74.01], [40.71, -74.006]]" in html


def test_route_map_is_lightweight():
    assert len(route_map(ROUTE).encode()) < 100_000
