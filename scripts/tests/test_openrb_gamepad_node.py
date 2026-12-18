"""Exercise local gamepad wiring and motor telemetry with an in-memory OpenRB."""

import math
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
try:
    import rclpy
except ModuleNotFoundError:
    rclpy = None
else:
    from diagnostic_msgs.msg import DiagnosticStatus
    from dualshock_input import ControllerState
    from openrb_gamepad_node import OpenRBGamepadNode


@unittest.skipUnless(rclpy, "source Jazzy for the ROS gamepad integration tests")
class OpenRBGamepadNodeTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, ROS_AUTOMATIC_DISCOVERY_RANGE="OFF",
                                     ROS_STATIC_PEERS="", ROS_DOMAIN_ID="183"))
        rclpy.init(args=[])
        self.addCleanup(rclpy.try_shutdown)
        self.drive = self.enterContext(patch("openrb_gamepad_node.OpenRBDrive")).return_value
        self.reader = self.enterContext(patch("openrb_gamepad_node.DualShockInput")).return_value
        self.clock = self.enterContext(patch("openrb_gamepad_node.time"))
        self.clock.monotonic.return_value = 10.0
        self.drive.phase, self.drive.reason = "disarmed", "waiting for operator"
        self.drive.connected = True
        self.drive.last_feedback = {}
        self.health = self.enterContext(patch("openrb_gamepad_node.pi_health"))
        self.health.return_value = DiagnosticStatus(name="Pi health")
        self.node = OpenRBGamepadNode("/fake-openrb")
        self.addCleanup(self.node.destroy_node)
        self.addCleanup(self.node.close)

    def test_release_and_disconnect_are_processed_before_more_motor_traffic(self):
        self.assertFalse({s.topic_name for s in self.node.subscriptions}
                         & {"/skala/cmd_vel", "/skala/drive/arm"})
        for event in ("release", "disconnect"):
            with self.subTest(event=event):
                self.drive.reset_mock()
                self.drive.phase = "ready"
                self.reader.poll.side_effect = OSError("disconnected") if event == "disconnect" else None
                self.reader.poll.return_value = ControllerState(ready=True)
                self.node.poll()
                calls = [c[0] for c in self.drive.method_calls]
                self.assertEqual(calls, ["disarm", "tick"])

    def test_publish_new_measurements_only_and_label_stale_feedback(self):
        published = {p.topic_name for p in self.node.publishers}
        self.assertTrue({"/pi/cpu_temperature", "/pi/wifi_signal_dbm", "/diagnostics"} <= published)
        self.node.joints = Mock()
        self.node.diagnostics = Mock()
        self.drive.last_feedback = {1: {
            "stamp": 9.9, "position": -2048, "velocity": -9, "goal": -9, "torque": 1,
            "load": 38, "pwm": 40, "decivolts": 109, "temp_c": 28, "watchdog": 10, "error": 0,
        }}
        self.node.publish_joints()
        self.node.publish_joints()
        self.node.joints.publish.assert_called_once()
        msg, = self.node.joints.publish.call_args.args
        self.assertEqual(msg.name, ["right_track_motor"])
        self.assertAlmostEqual(msg.position[0], -math.pi)
        self.assertAlmostEqual(msg.velocity[0], -9 * 0.229 * math.tau / 60)
        self.assertEqual(len(msg.effort), 0)
        self.node.publish_health()
        diagnostics, = self.node.diagnostics.publish.call_args.args
        self.assertEqual(diagnostics.status[1].level, DiagnosticStatus.OK)
        self.assertEqual({x.key: x.value for x in diagnostics.status[1].values}["torque"], "1")
        self.health.assert_called_once_with(diagnostics.header.stamp, self.node.temperature, self.node.wifi)
        self.drive.last_feedback[1]["error"] = 4
        self.node.publish_health()
        diagnostics, = self.node.diagnostics.publish.call_args.args
        self.assertEqual(diagnostics.status[1].level, DiagnosticStatus.ERROR)
        self.drive.connected = False
        self.node.publish_joints()
        self.node.publish_health()
        diagnostics, = self.node.diagnostics.publish.call_args.args
        self.assertEqual([d.level for d in diagnostics.status[1:3]], [DiagnosticStatus.STALE] * 2)
        self.assertEqual(diagnostics.status[-1].name, "Pi health")
