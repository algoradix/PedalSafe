"""The web app factory.

`create_app(network, geocoder)` serves Routes on an already-loaded Street
Network; `geocoder` turns a typed address into (lng, lat).
"""
from pathlib import Path

from flask import Flask, render_template, request

from scripts.geocoding import AddressNotFound, GeocoderUnavailable
from scripts.route_planner import NoRoute, generate_route
from scripts.maps import base_map, legend

ROOT = Path(__file__).resolve().parent.parent  # holds templates/ and static/


def create_app(network, geocoder):
    app = Flask("main", root_path=str(ROOT))

    @app.route("/", methods=("GET", "POST"))
    def root():
        if request.method == "POST":
            origin_address = request.form["origin"]
            destination_address = request.form["destination"]
            try:
                route_map, estimate, breakdown = generate_route(
                    network, geocoder, origin_address, destination_address
                )
            except AddressNotFound as error:
                return _error_page(f"We couldn't find \"{error.address}\". "
                                   "Try a fuller address, e.g. with the borough or zip code.")
            except GeocoderUnavailable:
                return _error_page("We couldn't look up those addresses right now. "
                                   "Please try again in a moment.")
            except NoRoute:
                return _error_page("No bike Route found between those addresses. "
                                   "Try a nearby starting point or destination.")
            return render_template("index.html",
                                   route_map=route_map,
                                   estimate=estimate,
                                   legend=legend(),
                                   safety_breakdown=breakdown,
                                   origin_address=origin_address,
                                   destination_address=destination_address)

        return render_template("index.html", route_map=base_map())

    return app


def _error_page(message):
    """The home page with a friendly message for the rider."""
    return render_template("index.html", route_map=base_map(), error=message)
