"""The web app factory.

`create_app(network, geocoder)` serves Routes on an already-loaded Street
Network; `geocoder` turns a typed address into (lng, lat).

A Route lives at a shareable `/?origin=…&destination=…` URL holding only the
two addresses; `/` alone is the empty base map.
"""
from pathlib import Path

from flask import Flask, render_template, request

from scripts.geocoding import AddressNotFound, GeocoderUnavailable
from scripts.route_planner import NoRoute, generate_route
from scripts.maps import base_map, legend

ROOT = Path(__file__).resolve().parent.parent  # holds templates/ and static/


def create_app(network, geocoder):
    app = Flask("main", root_path=str(ROOT))

    @app.get("/")
    def root():
        origin_address = request.args.get("origin", "").strip()
        destination_address = request.args.get("destination", "").strip()

        def page(**context):
            """The page, with the form kept filled in with the rider's addresses."""
            context.setdefault("route_map", base_map())
            return render_template("index.html",
                                   origin_address=origin_address,
                                   destination_address=destination_address,
                                   **context)

        if not origin_address and not destination_address:
            return page()
        if not origin_address or not destination_address:
            return page(missing="origin" if not origin_address else "destination")

        try:
            route_map, estimate, breakdown = generate_route(
                network, geocoder, origin_address, destination_address
            )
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
