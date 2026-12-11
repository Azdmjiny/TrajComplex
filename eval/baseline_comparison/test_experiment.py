"""Small synthetic checks, including circular Holding geometry."""
import importlib.util
from pathlib import Path
import unittest
import numpy as np

spec = importlib.util.spec_from_file_location("baseline", Path(__file__).with_name("run_experiment.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class BaselineTests(unittest.TestCase):
    def test_straight_track(self):
        p = np.column_stack([np.arange(40) * 1000., np.zeros((40, 2))])
        length, turn, _ = m.track_geometry(p)
        self.assertEqual(length, 39000.)
        self.assertAlmostEqual(turn, 0.)

    def test_holding_circle_retains_turn(self):
        a = np.linspace(0, 2 * np.pi, 181)
        p = np.column_stack([10000 * np.cos(a), 10000 * np.sin(a), np.zeros(len(a))])
        _, turn, _ = m.track_geometry(p)
        self.assertGreater(turn, 6.)
        self.assertLess(turn, 2 * np.pi + .01)

    def test_stationary_track(self):
        self.assertEqual(m.track_geometry(np.zeros((35, 3))), (0., 0., 0))

    def test_same_time_only_and_horizontal(self):
        a = np.array([[0., 0, 0], [0, 0, 0]])
        b = np.array([[3000., 4000, 99999], [6000, 8000, 0]])
        median, p05, count = m.pairwise_distances([(a, [0, 10]), (b, [0, 20])])
        self.assertEqual((median, p05, count), (5000., 5000., 1))

    def test_no_overlap_is_missing(self):
        a = np.zeros((1, 3))
        median, p05, count = m.pairwise_distances([(a, [0]), (a, [10])])
        self.assertTrue(np.isnan(median) and np.isnan(p05))
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
