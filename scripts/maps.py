"""Map pages: base tiles plus, at most, the Route. No street-network data is embedded."""
import folium

NYC_CENTRE = (40.7128, -74.0060)  # (lat, lng)
NYC_ZOOM = 11
ROUTE_COLOUR = "red"


def base_map():
    """HTML for a plain NYC base map (tiles only)."""
    return _new_map()._repr_html_()


def route_map(route):
    """HTML for the base map with only the Route drawn, fitted to the Route.

    `route` is a sequence of Nodes as (longitude, latitude) pairs.
    """
    points = [(node[1], node[0]) for node in route]
    m = _new_map()
    folium.PolyLine(points, color=ROUTE_COLOUR, weight=5, opacity=0.8).add_to(m)
    lats = [lat for lat, _ in points]
    lngs = [lng for _, lng in points]
    m.fit_bounds([[min(lats), min(lngs)], [max(lats), max(lngs)]])
    return m._repr_html_()


def _new_map():
    return folium.Map(location=NYC_CENTRE, zoom_start=NYC_ZOOM, tiles="OpenStreetMap")
