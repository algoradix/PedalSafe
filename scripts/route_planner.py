"""Plan a Route between two typed addresses on the loaded Street Network.

The travel-time estimate uses the Google Maps client; geocoding is passed in.
"""
from typing import NamedTuple, Optional

from scripts.google_client import GOOGLE_ERRORS, gmaps
from scripts.maps import route_map
from scripts.routing import plan_route

FEET_PER_METRE = 3.280839895
FEET_PER_MILE = 5280


class TravelEstimate(NamedTuple):
    distance_mi: float
    time_min: Optional[float]  # None when Google has no bicycling time to scale


def distance_and_time(route):
    """TravelEstimate for a Route: its length in miles and estimated minutes."""
    return TravelEstimate(distance_mi=round(route.length_ft / FEET_PER_MILE, 2),
                          time_min=_travel_time_min(route))


def _travel_time_min(route):
    route_m = route.length_ft / FEET_PER_METRE
    # Scale Google's bicycling time between Origin and Destination to the Route's length.
    origin, destination = route.nodes[0], route.nodes[-1]
    try:
        element = gmaps().distance_matrix(
            origins=(origin[1], origin[0]),
            destinations=(destination[1], destination[0]),
            mode="bicycling",
        )["rows"][0]["elements"][0]
    except GOOGLE_ERRORS:
        return None
    if element.get("status") != "OK" or not element["distance"]["value"]:
        return None
    google_m = element["distance"]["value"]
    google_s = element["duration"]["value"]
    return round(route_m * google_s / google_m / 60, 2)


class NoRoute(ValueError):
    """The Street Network has no Route from the Origin to the Destination."""


def generate_route(street_network, geocoder, origin_address, destination_address):
    """(Route map HTML, TravelEstimate) for the Route between two addresses.

    Raises AddressNotFound (from the geocoder) or NoRoute.
    """
    route = plan_route(street_network, geocoder(origin_address), geocoder(destination_address))
    if route is None:
        raise NoRoute(f"No Route from {origin_address!r} to {destination_address!r}")
    return route_map(route.nodes), distance_and_time(route)
