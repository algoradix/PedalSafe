"""Map pages: base tiles plus, at most, the Route. No street-network data is embedded."""
from enum import Enum

import folium

from scripts.protection import ProtectionLevel, protection_level
from scripts.routing import LaneClass

NYC_CENTRE = (40.7128, -74.0060)  # (lat, lng)
NYC_ZOOM = 11


class RouteLine(Enum):
    """How a stretch of Route is drawn: in the style of its Protection Level, or
    apart as Stairs, though Stairs count as No lane. Values: (label, colour, dash
    pattern or None)."""
    PROTECTED = (ProtectionLevel.PROTECTED.label, "green", None)
    PAINTED = (ProtectionLevel.PAINTED.label, "blue", None)
    SHARED = (ProtectionLevel.SHARED.label, "orange", None)
    NO_LANE = (ProtectionLevel.NO_LANE.label, "red", None)
    STAIRS = ("Stairs", "grey", "8 8")

    def __init__(self, label, colour, dash):
        self.label = label
        self.colour = colour
        self.dash = dash

    @classmethod
    def of(cls, lane_class):
        """The line a Segment with this Lane Class (None: no bike lane) is drawn as."""
        if lane_class is LaneClass.STAIRS:
            return cls.STAIRS
        return cls[protection_level(lane_class).name]


def legend():
    """(label, colour, dashed) for every line style a Route can be drawn in."""
    return [(line.label, line.colour, line.dash is not None) for line in RouteLine]


def base_map():
    """HTML for a plain NYC base map (tiles only)."""
    return _page(_new_map())


def route_map(route):
    """HTML for the base map with only the Route drawn, fitted to the Route.

    Each run of consecutive Segments at the same Protection Level is one line
    in that level's colour.
    """
    m = _new_map()
    for line, points in _runs(route.segments):
        folium.PolyLine([(lat, lng) for lng, lat in points],
                        color=line.colour, dash_array=line.dash, weight=5, opacity=0.8).add_to(m)
    lngs = [lng for segment in route.segments for lng, _ in segment.geometry]
    lats = [lat for segment in route.segments for _, lat in segment.geometry]
    m.fit_bounds([[min(lats), min(lngs)], [max(lats), max(lngs)]])
    return _page(m)


def _runs(segments):
    """(RouteLine, points as (lng, lat)) for each run of consecutive Segments
    drawn alike: Stairs, or else the same Protection Level. Each run starts where
    the previous one ends."""
    runs = []
    for segment in segments:
        line = RouteLine.of(segment.lane_class)
        if runs and runs[-1][0] is line:
            runs[-1][1].extend(segment.geometry[1:])
        else:
            runs.append((line, list(segment.geometry)))
    return runs


def _new_map():
    return folium.Map(location=NYC_CENTRE, zoom_start=NYC_ZOOM, tiles="OpenStreetMap")


def _page(m):
    """The map as a standalone HTML document that fills whatever frame shows it.

    (Folium's notebook HTML would nest it in a fixed-ratio frame of its own.)
    """
    return m.get_root().render()
