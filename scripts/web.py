"""The web app factory.

`create_app(network, geocoder, places)` serves Routes on an already-loaded
Street Network; `geocoder` turns a typed address into (lng, lat), and `places`
(scripts/places.py, or None for no suggestions) offers Address Suggestions to
the page through /suggestions and /places/<id>, so its API key stays here.

A Route lives at a shareable `/?origin=…&destination=…` URL holding the two
addresses; `/` alone is the empty base map. When the rider picked a suggested
place, `origin_at` / `destination_at` ("lat,lng") pin where it is, so a name
like a restaurant's isn't looked up again; the address text is then only shown.
"""
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from scripts.geocoding import AddressNotFound, GeocoderUnavailable, in_nyc
from scripts.route_planner import NoRoute, generate_route
from scripts.maps import base_map, legend

ROOT = Path(__file__).resolve().parent.parent  # holds templates/ and static/


MIN_SUGGESTION_CHARACTERS = 3
MAX_SUGGESTION_CHARACTERS = 200


def create_app(network, geocoder, places=None):
    app = Flask("main", root_path=str(ROOT))

    @app.get("/suggestions")
    def suggestions():
        """Address Suggestions for ?q=, as JSON; 503 when the service fails."""
        text = request.args.get("q", "").strip()
        if places is None or not (MIN_SUGGESTION_CHARACTERS <= len(text)
                                  <= MAX_SUGGESTION_CHARACTERS):
            return jsonify([])
        try:
            return jsonify(places.suggest(text, request.args.get("session")))
        except GeocoderUnavailable:
            return jsonify([]), 503

    @app.get("/places/<place_id>")
    def place(place_id):
        """A picked suggestion's point, as JSON {"lat", "lng"}."""
        if places is None:
            return jsonify(error="no places service"), 404
        try:
            lng, lat = places.locate(place_id, request.args.get("session"))
        except LookupError:
            return jsonify(error="unknown place"), 404
        except GeocoderUnavailable:
            return jsonify(error="places service unavailable"), 503
        return jsonify(lat=lat, lng=lng)

    @app.get("/")
    def root():
        origin_address = request.args.get("origin", "").strip()
        destination_address = request.args.get("destination", "").strip()
        origin_at = pinned_point(request.args.get("origin_at"))
        destination_at = pinned_point(request.args.get("destination_at"))

        def page(**context):
            """The page, with the form kept filled in with the rider's addresses."""
            context.setdefault("route_map", base_map())
            return render_template("index.html",
                                   origin_address=origin_address,
                                   destination_address=destination_address,
                                   origin_at=request.args.get("origin_at", "") if origin_at else "",
                                   destination_at=(request.args.get("destination_at", "")
                                                   if destination_at else ""),
                                   **context)

        if not origin_address and not destination_address:
            return page()
        if not origin_address or not destination_address:
            return page(missing="origin" if not origin_address else "destination")

        try:
            origin = origin_at or geocoder(origin_address)
            destination = destination_at or geocoder(destination_address)
            route_map, estimate, breakdown = generate_route(network, origin, destination)
        except AddressNotFound as error:
            return page(error=f"We couldn't find \"{error.address}\". "
                              "Try a fuller address, e.g. with the borough or zip code.")
        except GeocoderUnavailable:
            return page(error="We couldn't look up those addresses right now. "
                              "Please try again in a moment.")
        except NoRoute:
            return page(error="No bike Route found between those addresses. "
                              "Try a nearby starting point or destination.")
        return page(route_map=route_map, estimate=estimate,
                    legend=legend(), safety_breakdown=breakdown)

    return app


def pinned_point(text):
    """(lng, lat) from a "lat,lng" pin inside New York City, else None."""
    try:
        lat, lng = (float(part) for part in (text or "").split(","))
    except ValueError:
        return None
    return (lng, lat) if in_nyc(lng, lat) else None
