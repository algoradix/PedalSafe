"""Map pages: base tiles plus, at most, the Route. No street-network data is embedded."""
from enum import Enum

import folium
from branca.element import MacroElement
from folium.elements import JSCSSMixin
from jinja2 import Template

from scripts.protection import ProtectionLevel, protection_level
from scripts.routing import LaneClass

NYC_CENTRE = (40.7128, -74.0060)  # (lat, lng)
NYC_ZOOM = 11
# The basemap: OpenFreeMap's quiet light "positron" vector style (free, no API
# key, no usage limits), drawn in Leaflet by MapLibre. Without WebGL it falls
# back to plain OpenStreetMap tiles.
BASEMAP_STYLE = "https://tiles.openfreemap.org/styles/positron"
BASEMAP_ATTRIBUTION = ('<a href="https://openfreemap.org">OpenFreeMap</a> '
                       '© <a href="https://www.openmaptiles.org/">OpenMapTiles</a> '
                       'Data from <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>')
MAPLIBRE_JS = "https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js"
MAPLIBRE_CSS = "https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css"
MAPLIBRE_LEAFLET_JS = "https://unpkg.com/@maplibre/maplibre-gl-leaflet@0.0.22/leaflet-maplibre-gl.js"
FIT_PADDING_PX = 48
BASEMAP_TIMEOUT_MS = 6000  # then fall back to plain OpenStreetMap tiles

# Route lines and markers get a white outline and a soft shadow, so they read on any street.
ROUTE_STYLE = """<style>
  .leaflet-overlay-pane path {
    filter: drop-shadow(0 0 1.5px #fff) drop-shadow(0 0 1.5px #fff)
            drop-shadow(0 1px 3px rgba(15, 23, 42, 0.35));
  }
</style>"""


class RouteLine(Enum):
    """How a stretch of Route is drawn: in the style of its Protection Level, or
    apart as Stairs, though Stairs count as No lane. Values: (label, colour, dash
    pattern or None)."""
    PROTECTED = (ProtectionLevel.PROTECTED.label, "#16a34a", None)
    PAINTED = (ProtectionLevel.PAINTED.label, "#2563eb", None)
    SHARED = (ProtectionLevel.SHARED.label, "#f59e0b", None)
    NO_LANE = (ProtectionLevel.NO_LANE.label, "#dc2626", None)
    STAIRS = ("Stairs", "#64748b", "2 10")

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
    in that level's colour. The Origin and Destination are marked at its ends.
    """
    m = _new_map()
    m.get_root().header.add_child(folium.Element(ROUTE_STYLE))
    for line, points in _runs(route.segments):
        folium.PolyLine([(lat, lng) for lng, lat in points],
                        color=line.colour, dash_array=line.dash, weight=6, opacity=1,
                        line_cap="round", line_join="round").add_to(m)
    first = route.segments[0].geometry[0]
    last = route.segments[-1].geometry[-1]
    _end_marker(first, "Origin", fill="#ffffff").add_to(m)
    _end_marker(last, "Destination", fill="#0f172a").add_to(m)
    lngs = [lng for segment in route.segments for lng, _ in segment.geometry]
    lats = [lat for segment in route.segments for _, lat in segment.geometry]
    bounds = [[min(lats), min(lngs)], [max(lats), max(lngs)]]
    # Fitted without animation (an animated zoom cut short by the next fit leaves
    # the lines mis-scaled), and again once the frame has its final size.
    _script(m, f"""
      (function (map, bounds) {{
        function refit() {{
          map.invalidateSize();
          map.fitBounds(bounds, {{padding: [{FIT_PADDING_PX}, {FIT_PADDING_PX}], animate: false}});
        }}
        refit();
        window.addEventListener("load", refit);
        window.addEventListener("resize", refit);
      }})({m.get_name()}, {bounds});
    """)
    return _page(m)


def _end_marker(point, label, fill):
    """A round marker at one end of the Route: (lng, lat), named in its tooltip."""
    lng, lat = point
    return folium.CircleMarker((lat, lng), radius=8, color="#0f172a", weight=3,
                               fill=True, fill_color=fill, fill_opacity=1, tooltip=label)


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
    m = folium.Map(location=NYC_CENTRE, zoom_start=NYC_ZOOM, tiles=None)
    _Basemap(f"""
      (function (map) {{
        function osmTiles() {{
          L.tileLayer("https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{
            maxZoom: 19,
            attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          }}).addTo(map);
        }}
        var basemap;
        try {{
          basemap = L.maplibreGL({{style: "{BASEMAP_STYLE}",
                                  attribution: '{BASEMAP_ATTRIBUTION}'}}).addTo(map);
        }} catch (error) {{  // e.g. no WebGL, or MapLibre didn't load
          osmTiles();
          return;
        }}
        // If the vector style still hasn't loaded (slow or blocked), use plain tiles.
        setTimeout(function () {{
          if (!basemap.getMaplibreMap().isStyleLoaded()) {{
            // Hidden, not removed: removing it mid-load can upset Leaflet's panes.
            basemap.getContainer().style.display = "none";
            osmTiles();
          }}
        }}, {BASEMAP_TIMEOUT_MS});
      }})({m.get_name()});
    """).add_to(m)
    return m


class _MapScript(MacroElement):
    """Raw JavaScript placed among the map's own scripts, after the map is created."""
    _template = Template("{% macro script(this, kwargs) %}{{ this.js }}{% endmacro %}")

    def __init__(self, js):
        super().__init__()
        self.js = js


class _Basemap(JSCSSMixin, _MapScript):
    """The basemap script, with MapLibre and its Leaflet plugin loaded after Leaflet."""
    default_js = [("maplibre_gl", MAPLIBRE_JS), ("maplibre_gl_leaflet", MAPLIBRE_LEAFLET_JS)]
    default_css = [("maplibre_gl_css", MAPLIBRE_CSS)]


def _script(m, js):
    """Run `js` on the map page, after the map (and what was added before) exists."""
    _MapScript(js).add_to(m)


def _page(m):
    """The map as a standalone HTML document that fills whatever frame shows it.

    (Folium's notebook HTML would nest it in a fixed-ratio frame of its own.)
    """
    return m.get_root().render()
