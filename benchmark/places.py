"""The fixed NYC addresses the benchmark plans Routes between.

Each address maps to the (lng, lat) the stubbed geocoder returns for it. The
coordinates are endpoints of Segments in the street data near each landmark,
so every Origin/Destination resolves to a network point under both the old
and the refactored nearest-point lookup.
"""

PLACES = {
    "Washington Square Park, New York, NY": (-73.996974, 40.731409),
    "Union Square, New York, NY": (-73.98997, 40.735371),
    "Columbus Circle, New York, NY": (-73.981679, 40.76839),
    "Brooklyn Borough Hall, Brooklyn, NY": (-73.990666, 40.692497),
    "Grand Army Plaza, Brooklyn, NY": (-73.968999, 40.674713),
}

# (Origin, Destination) pairs, cycled through in order by the benchmark.
ROUTE_PAIRS = [
    ("Washington Square Park, New York, NY", "Union Square, New York, NY"),
    ("Columbus Circle, New York, NY", "Washington Square Park, New York, NY"),
    ("Brooklyn Borough Hall, Brooklyn, NY", "Grand Army Plaza, Brooklyn, NY"),
    ("Union Square, New York, NY", "Brooklyn Borough Hall, Brooklyn, NY"),
]
