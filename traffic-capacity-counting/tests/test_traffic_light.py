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

    def test_plan_cycle_uses_every_lanes_own_reading(self):
        capacities, times = plan_cycle([5.0, 18.0, 25.5, 40.0])
        self.assertEqual(capacities, [5.0, 18.0, 25.5, 40.0])
        self.assertEqual(times, [MIN_LANE_TIME, 36, 50, MAX_LANE_TIME])

    def test_plan_cycle_has_one_entry_per_lane(self):
        for lanes in range(1, 5):
            capacities, times = plan_cycle([25.0] * lanes)
            self.assertEqual(len(capacities), lanes)
            self.assertEqual(len(times), lanes)

    def test_lane_with_no_reading_yet_gets_the_minimum(self):
        capacities, times = plan_cycle([30.0, None])
        self.assertEqual(capacities, [30.0, 0.0])
        self.assertEqual(times, [60, MIN_LANE_TIME])

    def test_plan_cycle_rejects_bad_lane_counts(self):
        for capacities in ([], [10.0] * 5):
            with self.assertRaises(ValueError):
                plan_cycle(capacities)


if __name__ == "__main__":
    unittest.main()
