"""Plan a Route between two typed addresses on the loaded Street Network.

Geocoding is passed in; Travel Time is estimated locally from the Route's length.
"""
import math
from typing import NamedTuple

from scripts.maps import route_map
from scripts.protection import safety_breakdown
from scripts.routing import plan_route

FEET_PER_MILE = 5280
RIDING_SPEED_MPH = 10  # the Riding Speed every Travel Time assumes


class TravelEstimate(NamedTuple):
    distance_mi: float
    travel_time_min: int  # Travel Time, in whole minutes


def distance_and_time(route):
    """TravelEstimate for a Route: its length in miles and its Travel Time."""
    miles = route.length_ft / FEET_PER_MILE
    return TravelEstimate(distance_mi=round(miles, 2),
                          travel_time_min=math.floor(miles / RIDING_SPEED_MPH * 60 + 0.5))


class NoRoute(ValueError):
    """The Street Network has no Route from the Origin to the Destination."""


def generate_route(street_network, geocoder, origin_address, destination_address):
    """(Route map HTML, TravelEstimate, Safety Breakdown) for the Route between two addresses.

    Raises AddressNotFound (from the geocoder) or NoRoute.
    """
    route = plan_route(street_network, geocoder(origin_address), geocoder(destination_address))
    if route is None:
        raise NoRoute(f"No Route from {origin_address!r} to {destination_address!r}")
    return route_map(route), distance_and_time(route), safety_breakdown(route)
