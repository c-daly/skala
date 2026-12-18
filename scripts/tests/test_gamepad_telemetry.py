"""Exercise the ROS drive node with an in-memory OpenCR and controller."""

import os
import sys
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
try:
    import rclpy
except ModuleNotFoundError:
    rclpy = None
else:
    from opencr_usb import OpenCR
    from robot_telemetry import RobotTelemetry


DISARMED = b"bench disarmed sw1=released sw2=released d8=closed d7=low simulated_stop=clear"
ARMED = b"bench armed sw1=released sw2=released d8=closed d7=high simulated_stop=clear"


@unittest.skipUnless(rclpy, "source the Jazzy environment for the ROS integration test")
class GamepadTelemetryTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, ROS_AUTOMATIC_DISCOVERY_RANGE="OFF",
                                     ROS_STATIC_PEERS="", ROS_DOMAIN_ID="181"))
        rclpy.init(args=[])
        self.addCleanup(rclpy.try_shutdown)
        self.clock = self.enterContext(patch("robot_telemetry.time"))
        self.clock.monotonic.return_value = 10.0
        self.enterContext(patch("robot_telemetry.load_imu_calibration", return_value=None))
        self.state = SimpleNamespace(ready=True, held=False, stop=False, forward=0.0, turn=0.0)
        self.reader = Mock()
        self.reader.poll.return_value = self.state
        self.sent = []
        self.incoming = deque([DISARMED])
        self.uart = Mock()
        self.uart.read_line.side_effect = lambda timeout: self.incoming.popleft() if self.incoming else None
        self.uart.parse_status.side_effect = OpenCR.parse_status
        self.uart.send.side_effect = self.receive_command
        self.connect = self.enterContext(patch("robot_telemetry.control_connection"))
        self.connect.return_value.__enter__.return_value = self.uart
        self.node = RobotTelemetry("/fake-opencr", (2, -1), gamepad=self.reader)
        self.addCleanup(self.node.destroy_node)
        self.addCleanup(self.node.close_board)

    def receive_command(self, frame):
        replies = {b"TRACK?": b"track supported", b"ARM": ARMED, b"TRACK": b"track ready",
                   b"ENABLE": b"track enabled", b"DISARM": DISARMED,
                   b"IMU": b"imu detected=1 acc_raw=0,0,16000 gyro_raw=0,0,0"}
        for command in frame.splitlines():
            self.sent.append(command)
            if command in replies:
                self.incoming.append(replies[command])

    def tick(self, count=1):
        for _ in range(count):
            self.clock.monotonic.return_value += 0.01
            self.node.poll_serial()

    def arm_at_rest(self):
        self.state.forward = self.state.turn = 0.0
        self.state.held = False
        self.tick(8)
        self.state.held = True
        self.tick(8)
        self.assertEqual(self.node.drive.phase, "ready")

    def test_local_pad_controls_the_uart_and_keeps_telemetry(self):
        subscriptions = {sub.topic_name for sub in self.node.subscriptions}
        self.assertFalse(subscriptions.intersection({"/skala/cmd_vel", "/skala/drive/arm"}))
        pubs = {pub.topic_name for pub in self.node.publishers}
        self.assertTrue({"/opencr/drive/feedback", "/diagnostics", "/opencr/imu/gyro_raw"} <= pubs)
        self.arm_at_rest()
        self.state.forward = 1.0
        self.tick(6)
        self.assertIn(b"VEL -9 9", self.sent)
        self.state.forward, self.state.turn = 0.0, 1.0
        self.tick(6)
        self.assertIn(b"VEL -9 -9", self.sent)
        self.state.held = False
        self.tick(2)
        self.assertEqual(self.node.drive.phase, "disarmed")
        self.assertIn(b"DISARM", self.sent)
        self.assertFalse(self.node.status.armed)
        self.assertEqual(self.node.opencr_health().message, "disarmed, stop clear")
        self.assertEqual(self.node.imu_state, "raw counts")
        self.node.publish_health()
        self.connect.assert_called_once_with("/fake-opencr", "telemetry")

    def test_loss_of_wireless_reports_disarms_and_requires_fresh_press(self):
        self.arm_at_rest()
        self.state.forward = 1.0
        self.tick(6)
        self.state.ready = False
        self.tick(2)
        self.assertEqual(self.node.drive.phase, "disarmed")
        self.assertFalse(self.node.status.armed)
        self.sent.clear()
        self.state.ready = True
        self.tick(8)
        self.assertNotIn(b"TRACK?", self.sent)
        self.assertNotIn(b"VEL -9 9", self.sent)
        self.arm_at_rest()

    def test_uart_reconnect_with_l1_held_does_not_restart_tracks(self):
        self.arm_at_rest()
        self.state.forward = 1.0
        self.tick(6)
        read_line = self.uart.read_line.side_effect
        self.uart.read_line.side_effect = OSError("OpenCR unplugged")
        self.tick()
        self.assertIsNone(self.node.board)
        self.assertEqual(self.node.drive.phase, "disarmed")
        self.reader.close.assert_called()
        self.sent.clear()
        self.incoming.clear()
        self.incoming.append(DISARMED)
        self.uart.read_line.side_effect = read_line
        self.clock.monotonic.return_value += 3
        self.tick(8)
        self.assertIsNotNone(self.node.board)
        self.assertEqual(self.node.drive.phase, "disarmed")
        self.assertNotIn(b"TRACK?", self.sent)
        self.assertNotIn(b"VEL -9 9", self.sent)


if __name__ == "__main__":
    unittest.main()
