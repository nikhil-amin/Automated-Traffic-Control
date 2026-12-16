import random
import unittest

from traffic_light import MAX_LANE_TIME, MIN_LANE_TIME, green_time, green_times, plan_cycle


class GreenTimeTest(unittest.TestCase):

    def test_rule_matches_original(self):
        self.assertEqual(green_time(0), MIN_LANE_TIME)
        self.assertEqual(green_time(14.9), MIN_LANE_TIME)  # 28 s is below 30, so 15
        self.assertEqual(green_time(15), 30)
        self.assertEqual(green_time(22.7), 44)
        self.assertEqual(green_time(30), 60)
        self.assertEqual(green_time(31), MAX_LANE_TIME)
        self.assertEqual(green_time(100), MAX_LANE_TIME)

    def test_equal_readings_keep_one_timer_per_lane(self):
        # The old version keyed timers by reading, so equal readings merged and crashed the window
        self.assertEqual(green_times([20.0, 20.0, 20.0, 20.0]), [40, 40, 40, 40])

    def test_plan_cycle_has_one_entry_per_lane(self):
        for lanes in range(1, 5):
            capacities, times = plan_cycle(25.0, lanes, rng=random.Random(1))
            self.assertEqual(len(capacities), lanes)
            self.assertEqual(len(times), lanes)
            self.assertEqual(capacities[0], 25.0)

    def test_plan_cycle_rejects_bad_lane_counts(self):
        for lanes in (0, 5):
            with self.assertRaises(ValueError):
                plan_cycle(10.0, lanes)


if __name__ == "__main__":
    unittest.main()
