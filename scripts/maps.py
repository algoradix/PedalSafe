"""Map pages: base tiles plus, at most, the Route. No street-network data is embedded."""
import folium

from scripts.protection import ProtectionLevel, protection_level
from scripts.routing import LaneClass

NYC_CENTRE = (40.7128, -74.0060)  # (lat, lng)
NYC_ZOOM = 11

STAIRS = "Stairs"  # drawn apart, though Stairs count as No lane

# How each Protection Level, and Stairs, is drawn: (colour, dash pattern or None).
LINE_STYLES = {
    ProtectionLevel.PROTECTED: ("green", None),
    ProtectionLevel.PAINTED: ("blue", None),
    ProtectionLevel.SHARED: ("orange", None),
    ProtectionLevel.NO_LANE: ("red", None),
    STAIRS: ("grey", "8 8"),
}


def legend():
    """(label, colour, dashed) for every line style a Route can be drawn in."""
    return [(getattr(key, "label", key), colour, dash is not None)
            for key, (colour, dash) in LINE_STYLES.items()]


def base_map():
    """HTML for a plain NYC base map (tiles only)."""
    return _page(_new_map())


def route_map(route):
    """HTML for the base map with only the Route drawn, fitted to the Route.

    Each run of consecutive Segments at the same Protection Level is one line
    in that level's colour.
    """
    m = _new_map()
    for style, points in _runs(route.segments):
        colour, dash = LINE_STYLES[style]
        folium.PolyLine([(lat, lng) for lng, lat in points],
                        color=colour, dash_array=dash, weight=5, opacity=0.8).add_to(m)
    lngs = [lng for segment in route.segments for lng, _ in segment.geometry]
    lats = [lat for segment in route.segments for _, lat in segment.geometry]
    m.fit_bounds([[min(lats), min(lngs)], [max(lats), max(lngs)]])
    return _page(m)


def _runs(segments):
    """(line style, points as (lng, lat)) for each run of consecutive Segments
    drawn alike: Stairs, or else the same Protection Level. Each run starts where
    the previous one ends."""
    runs = []
    for segment in segments:
        style = STAIRS if segment.lane_class is LaneClass.STAIRS else protection_level(segment.lane_class)
        if runs and runs[-1][0] == style:
            runs[-1][1].extend(segment.geometry[1:])
        else:
            runs.append((style, list(segment.geometry)))
    return runs


def _new_map():
    return folium.Map(location=NYC_CENTRE, zoom_start=NYC_ZOOM, tiles="OpenStreetMap")


def _page(m):
    """The map as a standalone HTML document that fills whatever frame shows it.

    (Folium's notebook HTML would nest it in a fixed-ratio frame of its own.)
    """
    return m.get_root().render()
