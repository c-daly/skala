"""Exercise the attended calibration checks without opening an I2C device."""
import importlib.util
from pathlib import Path
import unittest

try:
    import adafruit_bno08x
    import rclpy
except ImportError:
    calibration = None
else:
    path = Path(__file__).resolve().parents[1] / "calibrate-bno085.py"
    spec = importlib.util.spec_from_file_location("calibrate_bno085", path)
    calibration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(calibration)


@unittest.skipUnless(calibration, "requires the BNO085 environment and ROS Jazzy")
class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.monitor = calibration.Monitor()
        self.monitor.start = 0.

    def hold(self, g, *, quality=3, mag_hz=50, spin=0.):
        for report, queue in self.monitor.samples.items():
            queue.clear()
            hz = mag_hz if report == calibration.MAG else 20
            values = {calibration.ACCEL: g, calibration.GYRO: (spin, 0., 0.)}
            for i in range(3 * hz):
                queue.append((i / hz, quality if report == calibration.MAG else 3,
                              values.get(report, (0., 0., 0.))))
        self.monitor.observe(3.)

    def test_unique_holds_and_save(self):
        self.hold((0., 0., 9.8))
        self.hold((0., 1., 9.7))
        self.hold((0., 9.8, 0.), spin=.5)
        self.assertEqual(len(self.monitor.poses), 1)
        self.hold((0., 9.8, 0.))
        self.hold((0., -9.8, 0.))
        self.assertFalse(self.monitor.ready(3.))
        self.hold((9.8, 0., 0.))
        self.assertTrue(self.monitor.ready(3.))
        self.assertFalse(self.monitor.ready(4.))
        self.hold((0., 0., 9.8), quality=1)
        self.assertFalse(self.monitor.ready(3.))
        self.hold((0., 0., 9.8), mag_hz=20)
        self.assertFalse(self.monitor.ready(3.))
        self.hold((0., 0., 9.8), quality=2)
        self.assertTrue(self.monitor.ready(3.))
        self.monitor.saved = True
        self.assertFalse(self.monitor.ready(3.))
