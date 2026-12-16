import threading
import time
import unittest

import numpy as np

from traffic_capacity import CapacityReader, SyntheticSource, open_source, parse_source


def demo_reading(lane, seconds):
    """Lane's demo scene measured at a given time into the demo."""
    source = SyntheticSource(lane)
    source.frame_number = int(seconds * source.fps)
    _, frame = source.read()
    return CapacityReader("demo", lane=lane).measure(frame, 0)


class CapacityTest(unittest.TestCase):

    def setUp(self):
        self.reader = CapacityReader("demo")

    def test_any_frame_size_is_measured(self):
        # The road mask is 640x480; other sizes used to crash
        for height, width in [(480, 640), (600, 600), (720, 1280), (240, 320)]:
            frame = np.full((height, width, 3), 128, dtype=np.uint8)
            capacity = self.reader.measure(frame, 0)
            self.assertGreaterEqual(capacity, 0.0)
            self.assertLessEqual(capacity, 100.0)

    def test_empty_road_reads_zero(self):
        frame = np.full((480, 640, 3), 128, dtype=np.uint8)
        self.assertEqual(self.reader.measure(frame, 0), 0.0)

    def test_synthetic_demo_produces_frames(self):
        ok, frame = SyntheticSource().read()
        self.assertTrue(ok)
        self.assertEqual(frame.shape, (480, 640, 3))

    def test_parse_source(self):
        self.assertEqual(parse_source("0"), 0)
        self.assertEqual(parse_source("demo"), "demo")
        self.assertEqual(parse_source("road.mp4"), "road.mp4")

    def test_missing_file_is_reported_not_raised(self):
        cap, reason = open_source("does-not-exist.mp4", lane=3)
        self.assertIsNone(cap)
        self.assertIn("not found", reason)
        self.assertIn("Lane 3", reason)


class LaneDemoTest(unittest.TestCase):

    def test_each_lane_has_its_own_traffic(self):
        # Same moment, different lanes: the demo scenes carry different numbers of cars
        counts = [SyntheticSource(lane).cars_at(10.0) for lane in range(1, 5)]
        self.assertGreater(len(set(counts)), 1)

    def test_more_cars_reads_higher(self):
        # Lane 2's demo is the quietest and lane 3's the busiest; the measurement should see that
        quiet = min(demo_reading(2, t) for t in (0, 10, 20))
        busy = max(demo_reading(3, t) for t in (0, 10, 20))
        self.assertGreater(busy, quiet)

    def test_demo_scenes_are_labelled_by_lane(self):
        cap, label = open_source("demo", lane=4)
        self.assertEqual(label, "Lane 4: synthetic demo")
        self.assertEqual(cap.lane, 4)


class ReaderThreadTest(unittest.TestCase):

    def test_each_lane_reader_measures_its_own_video(self):
        stop = threading.Event()
        readers = [CapacityReader("demo", stop, lane=lane) for lane in range(1, 5)]
        for reader in readers:
            reader.start()
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and any(r.capacity.get() is None for r in readers):
                time.sleep(0.05)
        finally:
            stop.set()
            for reader in readers:
                reader.join(timeout=2)

        readings = [reader.capacity.get() for reader in readers]
        self.assertTrue(all(reading is not None for reading in readings), readings)
        self.assertGreater(len(set(readings)), 1, readings)
        self.assertEqual([r.source_label.get() for r in readers],
                         ["Lane {}: synthetic demo".format(lane) for lane in range(1, 5)])


if __name__ == "__main__":
    unittest.main()
