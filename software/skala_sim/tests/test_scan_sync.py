"""Run with python3 software/skala_sim/tests/test_scan_sync.py."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from skala_sim.scan_sync import ScanOdometry


class ScanOdometryTest(unittest.TestCase):
    def test_scan_uses_acquisition_pose_in_either_callback_order(self):
        start = {'x': 1.0, 'y': 2.0, 'heading': math.radians(179)}
        end = {'x': 1.2, 'y': 2.1, 'heading': math.radians(-179)}
        for scan_first in (False, True):
            with self.subTest(scan_first=scan_first):
                sync = ScanOdometry()
                sync.add_pose(10, start)
                if scan_first:
                    sync.add_scan(10.05, [0.7])
                    self.assertIsNone(sync.observation)
                sync.add_pose(10.1, end)
                if not scan_first:
                    sync.add_scan(10.05, [0.7])
                stamp, pose, ranges = sync.observation
                self.assertEqual((stamp, ranges), (10.05, [0.7]))
                self.assertAlmostEqual(pose['x'], 1.1)
                self.assertAlmostEqual(pose['y'], 2.05)
                self.assertAlmostEqual(abs(pose['heading']), math.pi)
                sync.add_scan(10.0, [9.0])
                self.assertEqual(sync.observation[2], [0.7])
                sync.add_pose(1.0, start)
                self.assertIsNone(sync.observation)

    def test_rejects_scan_without_a_close_bracket(self):
        pose = {'x': 0, 'y': 0, 'heading': 0}
        sync = ScanOdometry()
        sync.add_pose(1, pose)
        sync.add_pose(2, pose)
        for stamp in (0.4, 1.5, 2.5):
            sync.add_scan(stamp, [1.0])
            self.assertIsNone(sync.observation)
        sync.add_pose(2.5, pose)
        self.assertEqual(sync.observation, (2.5, pose, [1.0]))


if __name__ == '__main__':
    unittest.main()
