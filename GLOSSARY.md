# PedalSafe

PedalSafe plans bike routes across New York City that favour protected cycling infrastructure over raw shortness.

## Language

### Street network

**Street Network**:
Every rideable Segment in New York City, joined where they meet; Routes are planned across it.
_Avoid_: graph, road network, road data

**Segment**:
One stretch of street between two intersections, carrying its length, its direction of traffic and its Lane Class.
_Avoid_: edge, road, link, row

**Lane Class**:
The level of physical protection a Segment offers cyclists: Class I (protected / off-street), Class II (painted lane beside traffic), Class III (shared, marked lane), a Link, Stairs, or none. A Segment may change class partway along, e.g. "begins I, ends II".
_Avoid_: bike lane type, bike_lane code, priority

**Link**:
A Lane Class for a short connector that joins bike lanes, ridden as if protected.
_Avoid_: connector, link (for a Segment)

**Stairs**:
A Lane Class for a Segment that is a flight of steps, where the bike must be carried; the least preferred of all.
_Avoid_: steps, staircase

**Protection Level**:
How protected a rider is on a Segment, as shown to them: Protected (Class I, and Links), Painted (Class II), Shared (Class III) or No lane (no Lane Class, and Stairs). A Segment that changes Lane Class partway counts at its lesser protection.
_Avoid_: lane colour, safety level

**One-way Segment**:
A Segment a cyclist may ride in only one direction: neither the bike lane nor the street carries two-way traffic.
_Avoid_: directed edge

### Routing

**Route**:
The sequence of Segments from an Origin to a Destination with the lowest total Safety Cost.
_Avoid_: path, shortest path, trip

**Origin** / **Destination**:
The point on the Street Network nearest to the location the rider gave for the start / end of their Route: an address they typed or picked from the Address Suggestions, or (Origin only) their current location.
_Avoid_: source, target, from/to node

**Address Suggestion**:
A New York City address, or a named place such as a restaurant, offered to the rider while they type an Origin or Destination. A picked suggestion fixes the Origin or Destination at that place, whatever its label says.
_Avoid_: autocomplete result, autofill, prediction

**Travel Time**:
The estimated minutes to ride a Route: its length at an assumed Riding Speed. Always an estimate.
_Avoid_: duration, ETA

**Riding Speed**:
The single average cycling speed, including stops, that Travel Time assumes.
_Avoid_: pace, velocity

**Safety Breakdown**:
The share of a Route's length at each Protection Level.
_Avoid_: lane mix, safety score

**Safety Cost**:
The cost of riding a Segment: its length multiplied by a penalty for its Lane Class, so a less protected Segment is treated as longer than it is.
_Avoid_: weight, bike_lane_weight, priority

**Safety Penalty**:
The multiplier a Lane Class applies to length when computing Safety Cost; Class I has the lowest penalty.
_Avoid_: multiplier, factor
