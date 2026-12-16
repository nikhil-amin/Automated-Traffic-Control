"""Automated Traffic Control: start the video reader and the monitor window.

Examples:
    python main.py                      # webcam 0, or the synthetic demo if there is none
    python main.py --source demo        # synthetic demo video, no camera needed
    python main.py --source traffic.mp4 --lanes 2
"""
import argparse
import os
import sys
import threading

from traffic_capacity import CapacityReader, parse_source, DEMO_SOURCE
from traffic_light import MAX_LANES
from GUI import GUI


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Adaptive traffic signal timing from a road video.")
    parser.add_argument("--source", default="0",
                        help="camera number (default 0), a video file path, or 'demo' for the built-in synthetic video")
    parser.add_argument("--lanes", type=int, default=MAX_LANES, choices=range(1, MAX_LANES + 1),
                        metavar="{1-%d}" % MAX_LANES,
                        help="number of lanes to simulate (default %d). Only lane 1 is measured from video." % MAX_LANES)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    source = parse_source(args.source)

    if isinstance(source, str) and source != DEMO_SOURCE and not os.path.isfile(source):
        print("Video file not found: {}".format(source))
        return 2

    stop = threading.Event()
    reader = CapacityReader(source, stop)  # reads video and measures lane 1 in a worker thread
    reader.start()

    try:
        exit_code = GUI(reader, args.lanes, sys.argv[:1])  # window runs on the main thread
    finally:
        stop.set()
        reader.join(timeout=2)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
