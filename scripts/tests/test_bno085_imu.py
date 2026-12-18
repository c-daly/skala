"""Check the wire format and ROS message semantics without an I2C device."""

from collections import deque
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
try:
    import adafruit_bno08x
    import rclpy
except ImportError:
    adafruit_bno08x = None
else:
    import bno085_imu as imu


@unittest.skipUnless(adafruit_bno08x, "requires the BNO085 environment and ROS Jazzy")
class Bno085Tests(unittest.TestCase):
    def test_batch_order_offsets_and_replayed_packet(self):
        reader = imu.ReportReader.__new__(imu.ReportReader)
        reader.now_ns = lambda: 12_123_000_000
        reader._debug = False
        reader._readings = {}
        reader.recent = {r: deque(maxlen=8) for r in imu.REPORTS}
        reader.on_sample = Mock()
        payload = b"".join((
            struct.pack("<Bi", 0xfb, 5),
            struct.pack("<BBBBhhh", imu.ACCEL, 254, 2, 1, 0, 0, 256),
            struct.pack("<Bi", 0xfa, -1),
            struct.pack("<BBBBhhh", imu.ACCEL, 255, 2, 5, 0, 0, 512),
        ))
        packet = adafruit_bno08x.Packet(struct.pack("<HBB", 4 + len(payload), 3, 97) + payload)
        reader._handle_packet(packet)
        reader._handle_packet(packet)
        self.assertEqual([c.args for c in reader.on_sample.call_args_list], [
            (imu.ACCEL, 12_122_600_000, 2, (0.0, 0.0, 1.0)),
            (imu.ACCEL, 12_122_900_000, 2, (0.0, 0.0, 2.0)),
        ])

    def test_combined_sample_freshness_units_and_accuracy(self):
        node = Mock()
        node.create_publisher.side_effect = lambda *_: Mock()
        streams = imu.MotionStreams(node)
        t = 2_000_000_000
        streams.received(imu.ROTATION, t - 500_000_000, 3, (0., 0., 0., 1.))
        streams.received(imu.ACCEL, t, 3, (0., 0., 9.8))
        streams.received(imu.GYRO, t, 2, (0., 1., 0.))
        streams.imu.publish.assert_not_called()
        streams.received(imu.ROTATION, t + 1_000, 0, (0., 0., 0., 0.9999))
        msg = streams.imu.publish.call_args.args[0]
        self.assertEqual((msg.header.frame_id, msg.header.stamp.nanosec), ("imu_link", 1_000))
        self.assertEqual((msg.orientation.w, msg.orientation_covariance[0]), (1., -1.))
        self.assertEqual((msg.linear_acceleration.z, msg.angular_velocity.y), (9.8, 1.))
        streams.received(imu.MAG, t, 2, (50., -25., 0.))
        field = streams.mag.publish.call_args.args[0].magnetic_field
        self.assertAlmostEqual(field.x, 50e-6, places=12)
        self.assertAlmostEqual(field.y, -25e-6, places=12)
        streams.received(imu.GYRO, t + 20_000, 2, (1., 0., 0.))
        streams.imu.publish.assert_called_once()


if __name__ == "__main__":
    unittest.main()
