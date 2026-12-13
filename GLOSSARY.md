# PedalSafe

PedalSafe plans bike routes across New York City that favour protected cycling infrastructure over raw shortness.

## Language

### Street network

**Segment**:
One stretch of street between two intersections, carrying its length, its direction of traffic and its Lane Class.
_Avoid_: edge, road, link, row

**Lane Class**:
The level of physical protection a Segment offers cyclists: Class I (protected / off-street), Class II (painted lane beside traffic), Class III (shared, marked lane), or none. A Segment may change class partway along, e.g. "begins I, ends II".
_Avoid_: bike lane type, bike_lane code, priority

**One-way Segment**:
A Segment a cyclist may ride in only one direction: neither the bike lane nor the street carries two-way traffic.
_Avoid_: directed edge

### Routing

**Route**:
The sequence of Segments from an Origin to a Destination with the lowest total Safety Cost.
_Avoid_: path, shortest path, trip

**Origin** / **Destination**:
The point on the street network nearest to the address the rider typed for the start / end of their Route.
_Avoid_: source, target, from/to node

**Safety Cost**:
The cost of riding a Segment: its length multiplied by a penalty for its Lane Class, so a less protected Segment is treated as longer than it is.
_Avoid_: weight, bike_lane_weight, priority

**Safety Penalty**:
The multiplier a Lane Class applies to length when computing Safety Cost; Class I has the lowest penalty.
_Avoid_: multiplier, factor
