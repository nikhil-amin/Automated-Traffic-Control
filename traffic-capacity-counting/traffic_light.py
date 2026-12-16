"""Turns lane capacity readings into green light times.

Every lane is measured from its own video source (a camera, a video file
or a built-in synthetic demo scene), so every reading passed in here comes
from the same measurement. Nothing is made up.
"""

MIN_LANE_TIME = 15  # min time for a lane in 15 seconds
MAX_LANE_TIME = 60  # max time for a lane in 60 seconds
MAX_LANES = 4  # the monitor window has rows for 4 lanes


def green_time(capacity):
    """Green light time in seconds for one lane's capacity (in percent).

    Same rule as the original version: twice the capacity, with anything
    below 30 seconds set to MIN_LANE_TIME and anything above 60 seconds
    capped at MAX_LANE_TIME.
    """
    seconds = int(capacity) * 2
    if seconds < 30:
        return MIN_LANE_TIME
    if seconds > 60:
        return MAX_LANE_TIME
    return seconds


def green_times(capacities):
    """Green light times, one per lane, in lane order.

    Kept as a list indexed by lane (not a dict keyed by reading), so two
    lanes with the same reading still each get their own timer.
    """
    return [green_time(c) for c in capacities]


def plan_cycle(capacities):
    """Readings and green times for one full cycle of all lanes.

    capacities holds one measured reading per lane, in lane order.
    Returns (capacities, times), both lists with one entry per lane.
    """
    if not 1 <= len(capacities) <= MAX_LANES:
        raise ValueError("there must be between 1 and {} lanes".format(MAX_LANES))

    capacities = [round(float(c or 0.0), 2) for c in capacities]
    times = green_times(capacities)
    print("[Capacity %] =>", capacities,
          "\n[Green time s] =>", times,
          "\n[Cycle time] =>", sum(times), "seconds")
    return capacities, times
