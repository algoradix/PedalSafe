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
