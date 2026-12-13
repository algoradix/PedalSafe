"""Summary statistics for benchmark measurements."""

import math
import statistics


def summarize_latencies(latencies):
    """Summarise request latencies (seconds): count, median, p95, min, max.

    p95 uses the nearest-rank method, so with few requests it is simply the
    slowest one rather than an interpolated value.
    """
    ordered = sorted(latencies)
    rank = math.ceil(0.95 * len(ordered))
    return {
        "count": len(ordered),
        "median": statistics.median(ordered),
        "p95": ordered[rank - 1],
        "min": ordered[0],
        "max": ordered[-1],
    }
