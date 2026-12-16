import unittest

import numpy as np

from traffic_capacity import CapacityReader, SyntheticSource, open_source, parse_source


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
        cap, reason = open_source("does-not-exist.mp4")
        self.assertIsNone(cap)
        self.assertIn("not found", reason)


if __name__ == "__main__":
    unittest.main()
