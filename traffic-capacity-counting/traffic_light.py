"""Turns lane capacity readings into green light times.

Only lane 1 is measured from video. Lanes 2 to 4 have no camera yet, so
their readings are simulated with random numbers and marked as simulated
in the window and in the console.
"""
import random

MIN_LANE_TIME = 15  # min time for a lane in 15 seconds
MAX_LANE_TIME = 60  # max time for a lane in 60 seconds
MAX_LANES = 4  # the monitor window has rows for 4 lanes

# Range of the simulated readings for lanes 2 to 4, in percent
SIMULATED_MIN = 2.00
SIMULATED_MAX = 50.99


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


def simulated_capacity(rng=random):
    """A random reading for a lane that has no camera."""
    return round(rng.uniform(SIMULATED_MIN, SIMULATED_MAX), 2)


def plan_cycle(lane1_capacity, number_of_lanes, rng=random):
    """Readings and green times for one full cycle of all lanes.

    Returns (capacities, times), both lists with one entry per lane.
    Lane 1 uses the measured reading; the other lanes are simulated.
    """
    if not 1 <= number_of_lanes <= MAX_LANES:
        raise ValueError("number_of_lanes must be between 1 and {}".format(MAX_LANES))

    capacities = [round(lane1_capacity, 2)]
    for _ in range(number_of_lanes - 1):
        capacities.append(simulated_capacity(rng))

    times = green_times(capacities)
    if number_of_lanes == 1:
        note = "(measured)"
    elif number_of_lanes == 2:
        note = "(lane 1 measured, lane 2 simulated)"
    else:
        note = "(lane 1 measured, lanes 2-{} simulated)".format(number_of_lanes)
    print("[Capacity %] =>", capacities, note,
          "\n[Green time s] =>", times,
          "\n[Cycle time] =>", sum(times), "seconds")
    return capacities, times
