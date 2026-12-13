"""Map pages: base tiles plus, at most, the Route. No street-network data is embedded."""
import folium

from scripts.protection import ProtectionLevel, protection_level

NYC_CENTRE = (40.7128, -74.0060)  # (lat, lng)
NYC_ZOOM = 11

PROTECTION_COLOURS = {
    ProtectionLevel.PROTECTED: "green",
    ProtectionLevel.PAINTED: "blue",
    ProtectionLevel.SHARED: "orange",
    ProtectionLevel.NO_LANE: "red",
}


def base_map():
    """HTML for a plain NYC base map (tiles only)."""
    return _new_map()._repr_html_()


def route_map(route):
    """HTML for the base map with only the Route drawn, fitted to the Route.

    Each run of consecutive Segments at the same Protection Level is one line
    in that level's colour.
    """
    m = _new_map()
    for level, points in _runs(route.segments):
        folium.PolyLine([(lat, lng) for lng, lat in points],
                        color=PROTECTION_COLOURS[level], weight=5, opacity=0.8).add_to(m)
    lngs = [lng for segment in route.segments for lng, _ in segment.geometry]
    lats = [lat for segment in route.segments for _, lat in segment.geometry]
    m.fit_bounds([[min(lats), min(lngs)], [max(lats), max(lngs)]])
    return m._repr_html_()


def _runs(segments):
    """(Protection Level, points as (lng, lat)) for each run of consecutive Segments
    at the same level. Each run starts where the previous one ends."""
    runs = []
    for segment in segments:
        level = protection_level(segment.lane_class)
        if runs and runs[-1][0] == level:
            runs[-1][1].extend(segment.geometry[1:])
        else:
            runs.append((level, list(segment.geometry)))
    return runs


def _new_map():
    return folium.Map(location=NYC_CENTRE, zoom_start=NYC_ZOOM, tiles="OpenStreetMap")
