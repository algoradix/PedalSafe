"""Address Suggestions from Google Places Autocomplete (Places API (New); ADR 0003).

The browser never sees the API key: it asks this server's /suggestions and
/places/<id> routes (scripts/web.py), which call Google from here.

A rider's typing, from the first keystroke to the picked suggestion, is one
autocomplete *session*: every request in it carries the same session token, so
Google bills the whole session once, and looking up the picked place's
location closes it.

Both calls raise GeocoderUnavailable when Google fails or can't be reached.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from scripts.geocoding import NYC_BBOX, GeocoderUnavailable

AUTOCOMPLETE_URL = "https://places.googleapis.com/v1/places:autocomplete"
PLACE_URL = "https://places.googleapis.com/v1/places/"
TIMEOUT_S = 5
MAX_SUGGESTIONS = 6
# Google place IDs are URL-safe base64-ish text; anything else is refused
# before it is put in a URL path.
PLACE_ID = re.compile(r"^[A-Za-z0-9_-]{1,512}$")
SESSION = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class GooglePlaces:
    def __init__(self, api_key):
        self.api_key = api_key

    def suggest(self, text, session=None):
        """Up to MAX_SUGGESTIONS places in New York City for the typed text, each
        {"label", "name", "detail", "place_id"}. `detail` may be empty."""
        west, south, east, north = NYC_BBOX
        body = {
            "input": text,
            "locationRestriction": {"rectangle": {
                "low": {"latitude": south, "longitude": west},
                "high": {"latitude": north, "longitude": east},
            }},
            "includedRegionCodes": ["us"],
        }
        if session and SESSION.match(session):
            body["sessionToken"] = session
        reply = self._call(urllib.request.Request(
            AUTOCOMPLETE_URL, data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json", "X-Goog-Api-Key": self.api_key}))
        return [s for s in map(_suggestion, reply.get("suggestions", [])) if s][:MAX_SUGGESTIONS]

    def locate(self, place_id, session=None):
        """The picked place's (lng, lat). Raises LookupError for a malformed place ID."""
        if not PLACE_ID.match(place_id or ""):
            raise LookupError(f"Not a place ID: {place_id!r}")
        url = PLACE_URL + place_id
        if session and SESSION.match(session):
            url += "?" + urllib.parse.urlencode({"sessionToken": session})
        reply = self._call(urllib.request.Request(url, headers={
            "X-Goog-Api-Key": self.api_key, "X-Goog-FieldMask": "location"}))
        try:
            location = reply["location"]
            return float(location["longitude"]), float(location["latitude"])
        except (KeyError, TypeError, ValueError) as error:
            raise GeocoderUnavailable(f"Google sent no location for {place_id!r}") from error

    def _call(self, request):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                reply = json.load(response)
        except (OSError, ValueError) as error:
            # OSError covers timeouts, connection errors and (as HTTPError) non-2xx replies.
            raise GeocoderUnavailable(f"Google Places failed: {error!r}") from error
        if not isinstance(reply, dict):
            raise GeocoderUnavailable("Google Places sent an unexpected reply")
        return reply


def _suggestion(item):
    """A suggestion from one of Google's, or None if it isn't a place prediction."""
    prediction = item.get("placePrediction") if isinstance(item, dict) else None
    if not prediction or not prediction.get("placeId"):
        return None
    structured = prediction.get("structuredFormat") or {}
    name = (structured.get("mainText") or {}).get("text", "")
    detail = (structured.get("secondaryText") or {}).get("text", "")
    label = (prediction.get("text") or {}).get("text") or ", ".join(filter(None, [name, detail]))
    if not label:
        return None
    return {"label": label, "name": name or label, "detail": detail if name else "",
            "place_id": prediction["placeId"]}
