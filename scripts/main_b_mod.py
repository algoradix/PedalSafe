"""Plan a Route between two typed addresses on the loaded Street Network.

The travel-time estimate uses the Google Maps client; geocoding is passed in.
"""
from functools import cache

import googlemaps

from scripts.config import google_maps_key
from scripts.maps import route_map
from scripts.routing import plan_route

FEET_PER_KM = 3280.8398950131
MILES_PER_KM = 0.621371


@cache
def gmaps():
    # created on first use so the module imports without a key (e.g. in tests)
    return googlemaps.Client(key=google_maps_key())


def distance_and_time(route):
    """[distance in miles, estimated minutes] for a Route."""
    distance_km = round(route.length_ft / FEET_PER_KM, 2)
    distance_mi = round(distance_km * MILES_PER_KM, 2)

    # Scale Google's bicycling time between Origin and Destination to the Route's length.
    origin, destination = route.nodes[0], route.nodes[-1]
    element = gmaps().distance_matrix(
        origins=(origin[1], origin[0]),
        destinations=(destination[1], destination[0]),
        mode="bicycling",
    )["rows"][0]["elements"][0]
    gmaps_distance = float(element["distance"]["text"].split(" ")[0])
    gmaps_trav_time = float(element["duration"]["text"].split(" ")[0])
    time_min = round((distance_km * gmaps_trav_time) / gmaps_distance, 2)

    return [distance_mi, time_min]


class NoRoute(ValueError):
    """The Street Network has no Route from the Origin to the Destination."""


def generate_route(street_network, geocoder, origin_address, destination_address):
    """[Route map HTML, [miles, minutes]] for the Route between two addresses.

    Raises AddressNotFound (from the geocoder) or NoRoute.
    """
    route = plan_route(street_network, geocoder(origin_address), geocoder(destination_address))
    if route is None:
        raise NoRoute(f"No Route from {origin_address!r} to {destination_address!r}")
    return [route_map(route.nodes), distance_and_time(route)]
