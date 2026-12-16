"""Automated Traffic Control: start one video reader per lane and the monitor window.

Every lane is measured from its own source: a camera number, a video file,
or 'demo' for that lane's built-in synthetic scene.

Examples:
    python main.py                                   # lane 1 from webcam 0, lanes 2-4 from their demo scenes
    python main.py --source demo                     # all four lanes from demo scenes, no camera needed
    python main.py --lane2 north.mp4 --lane3 east.mp4 --lane4 south.mp4
    python main.py --source traffic.mp4 --lanes 2    # two lanes: the video file and lane 2's demo
"""
import argparse
import os
import sys
import threading

from traffic_capacity import CapacityReader, parse_source, DEMO_SOURCE
from traffic_light import MAX_LANES


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Adaptive traffic signal timing. Each lane is measured from its own video source.",
        epilog="A source is a camera number (0, 1, ...), a path to a video file, or 'demo' for "
               "that lane's built-in synthetic scene. One camera can feed only one lane.")
    parser.add_argument("--source", "--lane1", dest="lane1", default="0",
                        metavar="SOURCE", help="lane 1's source (default 0, the first webcam)")
    for lane in range(2, MAX_LANES + 1):
        parser.add_argument("--lane{}".format(lane), dest="lane{}".format(lane), default=DEMO_SOURCE,
                            metavar="SOURCE", help="lane {}'s source (default demo)".format(lane))
    parser.add_argument("--lanes", type=int, default=MAX_LANES, choices=range(1, MAX_LANES + 1),
                        metavar="{1-%d}" % MAX_LANES,
                        help="number of lanes to run (default %d)" % MAX_LANES)
    return parser.parse_args(argv)


def lane_sources(args):
    """The parsed source of each lane in use, in lane order."""
    return [parse_source(getattr(args, "lane{}".format(lane))) for lane in range(1, args.lanes + 1)]


def check_sources(sources):
    """Returns a problem to report, or None if every lane's source can be tried."""
    cameras = {}
    for lane, source in enumerate(sources, start=1):
        if isinstance(source, int):
            if source in cameras:
                return ("Camera {} is set for lanes {} and {}. One camera can feed only one lane; "
                        "use 'demo' or a video file for the other lane.".format(source, cameras[source], lane))
            cameras[source] = lane
        elif source != DEMO_SOURCE and not os.path.isfile(source):
            return "Lane {}: video file not found: {}".format(lane, source)
    return None


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    sources = lane_sources(args)

    problem = check_sources(sources)
    if problem:
        print(problem)
        return 2

    from GUI import GUI  # imported here so the checks above work without a display

    stop = threading.Event()
    readers = [CapacityReader(source, stop, lane=lane) for lane, source in enumerate(sources, start=1)]
    for reader in readers:
        reader.start()  # each lane is read and measured in its own worker thread

    try:
        exit_code = GUI(readers, sys.argv[:1])  # window runs on the main thread
    finally:
        stop.set()
        for reader in readers:
            reader.join(timeout=2)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
