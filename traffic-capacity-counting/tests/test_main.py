import unittest

from main import check_sources, lane_sources, parse_args


class LaneOptionsTest(unittest.TestCase):

    def test_defaults_one_camera_per_lane(self):
        # Lane n tries camera n-1; lanes whose camera isn't connected show their demo scene
        self.assertEqual(lane_sources(parse_args([])), [0, 1, 2, 3])
        self.assertIsNone(check_sources(lane_sources(parse_args([]))))

    def test_demo_flag(self):
        self.assertTrue(parse_args(["--demo"]).demo)
        self.assertFalse(parse_args([]).demo)

    def test_each_lane_takes_its_own_source(self):
        args = parse_args(["--source", "demo", "--lane2", "1", "--lane3", "east.mp4", "--lane4", "demo"])
        self.assertEqual(lane_sources(args), ["demo", 1, "east.mp4", "demo"])

    def test_lane1_is_another_name_for_source(self):
        self.assertEqual(lane_sources(parse_args(["--lane1", "2"]))[0], 2)

    def test_lanes_limits_the_sources_used(self):
        self.assertEqual(lane_sources(parse_args(["--lanes", "2", "--lane3", "missing.mp4"])), [0, 1])

    def test_one_camera_cannot_feed_two_lanes(self):
        problem = check_sources([0, 0, "demo", "demo"])
        self.assertIn("Camera 0", problem)

    def test_missing_video_file_is_reported(self):
        self.assertIn("Lane 2", check_sources([0, "missing.mp4"]))

    def test_valid_sources_pass(self):
        self.assertIsNone(check_sources([0, 1, "demo", "demo"]))


if __name__ == "__main__":
    unittest.main()
