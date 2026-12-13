"""Protection Level: how protected a rider is on a Segment, as shown to them.

The one mapping from Lane Class to Protection Level, read by both the Route
drawing and the Safety Breakdown.
"""
from enum import Enum

from scripts.routing import LaneClass


class ProtectionLevel(Enum):
    """Protection Levels, most protected first."""
    PROTECTED = "Protected"
    PAINTED = "Painted"
    SHARED = "Shared"
    NO_LANE = "No lane"

    @property
    def label(self):
        return self.value


# A Segment that changes Lane Class partway counts at its lesser protection.
_LEVEL = {
    LaneClass.CLASS_I: ProtectionLevel.PROTECTED,
    LaneClass.LINK: ProtectionLevel.PROTECTED,
    LaneClass.CLASS_II: ProtectionLevel.PAINTED,
    LaneClass.BEGINS_I_ENDS_II: ProtectionLevel.PAINTED,
    LaneClass.BEGINS_II_ENDS_I: ProtectionLevel.PAINTED,
    LaneClass.CLASS_III: ProtectionLevel.SHARED,
    LaneClass.BEGINS_I_ENDS_III: ProtectionLevel.SHARED,
    LaneClass.BEGINS_III_ENDS_I: ProtectionLevel.SHARED,
    LaneClass.BEGINS_II_ENDS_III: ProtectionLevel.SHARED,
    LaneClass.BEGINS_III_ENDS_II: ProtectionLevel.SHARED,
    LaneClass.STAIRS: ProtectionLevel.NO_LANE,
    None: ProtectionLevel.NO_LANE,
}


def protection_level(lane_class):
    """The Protection Level of a Segment with this Lane Class (None: no bike lane)."""
    return _LEVEL[lane_class]


def safety_breakdown(route):
    """The Route's Safety Breakdown: [(Protection Level, whole percent of its length)],
    most protected first, summing to 100, without levels at 0%."""
    lengths = dict.fromkeys(ProtectionLevel, 0.0)
    for segment in route.segments:
        lengths[protection_level(segment.lane_class)] += segment.length_ft
    total = sum(lengths.values())
    if total <= 0:
        return []
    # Largest remainder: round down, then give the leftover points to the largest
    # fractions (ties to the more protected level), so the shares sum to 100.
    exact = {level: 100 * length / total for level, length in lengths.items()}
    percents = {level: int(share) for level, share in exact.items()}
    leftover = 100 - sum(percents.values())
    by_remainder = sorted(ProtectionLevel, key=lambda level: percents[level] - exact[level])
    for level in by_remainder[:leftover]:
        percents[level] += 1
    return [(level, percents[level]) for level in ProtectionLevel if percents[level] > 0]
