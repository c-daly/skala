"""Test camera displacement using artificial texture without ROS or hardware."""
from pathlib import Path
import runpy
import unittest

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None


@unittest.skipIf(cv2 is None, "requires the Pi's OpenCV and NumPy")
class TestCameraMotion(unittest.TestCase):
    @staticmethod
    def scene(seed=0):
        texture = np.random.default_rng(seed).integers(0, 255, (600, 800), np.uint8)
        return cv2.GaussianBlur(texture, (7, 7), 2)

    def setUp(self):
        script = Path(__file__).resolve().parents[1] / "check-camera-motion.py"
        self.displacement = runpy.run_path(str(script))["displacement"]

    def test_horizontal_vertical_and_still(self):
        source = self.scene()
        for dx, dy in [(0, 0), (-48, 2), (0, 40), (2, 68), (-61, -6)]:
            with self.subTest(dx=dx, dy=dy):
                transform = np.float32([[1, 0, dx], [0, 1, dy]])
                frame = cv2.warpAffine(source, transform, (800, 600))
                measured = self.displacement(source, frame)
                self.assertIsNotNone(measured)
                np.testing.assert_allclose(measured[:2], (dx, dy), atol=0.5)

    def test_untrackable_is_distinct_from_stationary(self):
        source = self.scene()
        for other in [np.zeros_like(source), self.scene(42), source[:200]]:
            self.assertIsNone(self.displacement(source, other))
