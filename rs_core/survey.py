"""Scan points round a location's centre: CMDR Armchair's hexagon pattern.

Rhino Field Guide v0.8, 4.3: the centre, six stops at 3.4 km, twelve at 5.5 km -
one hexagon turned 30 degrees, one in line with the inner stops. The centre is
where the map's centre was set and is not a stop here.

No tkinter. Tests in rs_tests/test_survey.py.
"""

import math

from rs_core import measure

# (metres from the centre, bearing of the first stop), in the order they are
# added. The turned outer hexagon first: its stops lie 3.1 km from the inner
# ones, the aligned ones 2.1 km, inside ground the inner stops already scan.
RINGS = ((3400.0, 0.0), (5500.0, 30.0), (5500.0, 0.0))
PER_RING = 6

# The arrow reads HERE this close to a stop, metres.
ARRIVE_M = 250.0
# An SRV fix this close to a stop scans it. Over ARRIVE_M: a landing anywhere
# the arrow reads HERE counts.
DONE_M = 500.0


def rings_within(border_m=None):
    """How many of RINGS lie inside a border of that radius; all of them without one."""
    if not border_m:
        return len(RINGS)
    return sum(1 for radius, _ in RINGS if radius <= border_m)


def points(rings):
    """[(x, y)] metres east and north of the centre: PER_RING stops for each of
    the first `rings` RINGS. A stop keeps its index when rings are added."""
    found = []
    for radius, first in RINGS[:max(0, rings)]:
        for k in range(PER_RING):
            angle = math.radians(first + k * 360.0 / PER_RING)
            found.append((radius * math.sin(angle), radius * math.cos(angle)))
    return found


def latlon(x, y, origin, radius):
    """(lat, lon) of metres east and north of `origin`: measure.to_metres backwards."""
    scale = measure.metres_per_degree(radius)
    lat0, lon0 = origin
    lon = lon0 + x / (scale * math.cos(math.radians(lat0)))
    return lat0 + y / scale, (lon + 180.0) % 360.0 - 180.0


def reached(spots, x, y, within=DONE_M):
    """Indices of the `spots` within `within` metres of (x, y)."""
    return {index for index, (sx, sy) in enumerate(spots)
            if math.hypot(sx - x, sy - y) <= within}


def nearest(spots, done, x, y):
    """Index of the stop nearest to (x, y) that is not in `done`, or None."""
    left = [(math.hypot(sx - x, sy - y), index) for index, (sx, sy) in enumerate(spots)
            if index not in done]
    return min(left)[1] if left else None
