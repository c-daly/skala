"""Direct movements and their authority boundaries. ROS checks run under Jazzy."""

import json
import math
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/skala_sim"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/skala_body"))
from skala_body.session import BodyUnavailable
from skala_sim.body_adapter import SimulatorBody
from skala_sim.direct_control import DirectControl, DRIVE_LEASE_S
from skala_sim.gym_protocol import RequestError

SHARE = Path(__file__).resolve().parents[2] / "software/skala_sim"
GEOMETRY = json.loads((SHARE / "models/skala/geometry.json").read_text())


def control() -> DirectControl:
    direct = DirectControl(GEOMETRY, 0.286, 0.25, 0.8)
    direct.motion, direct.position = (0.0, 0.0), (0.2, -0.1)
    direct.start()
    return direct


class Setpoints(unittest.TestCase):
    def test_partial_update_while_moving_and_independent_head(self):
        drive = control()
        drive.update({"left_track": [0.05], "right_track": [0.1]}, 0)
        self.assertAlmostEqual(drive.twist[0], 0.075)
        self.assertGreater(drive.twist[1], 0)
        drive.update({"left_track": [0.12]}, 1)
        self.assertLess(drive.twist[1], 0)
        drive.update({"camera_tilt": [0.3]}, 2)
        sample = drive.observation()
        self.assertEqual(sample["track_target"], [0.12, 0.1])
        self.assertEqual(sample["camera_target"], [0.2, 0.3])
        self.assertEqual(sample["camera_position"], [0.2, -0.1])
        self.assertEqual(sample["body_velocity"], [0, 0])
        self.assertEqual(drive.deadline, 1 + DRIVE_LEASE_S)
        with self.assertRaises(RequestError):
            drive.update({"right_track": [0.2]}, 1 + DRIVE_LEASE_S)
        drive.clear()
        drive.start()
        self.assertEqual(drive.twist, (0, 0))
        self.assertIsNone(drive.deadline)

    def test_spin_reverse_and_zero(self):
        drive = control()
        drive.update({"left_track": [-0.1144], "right_track": [0.1144]}, 0)
        self.assertEqual(drive.twist, (0, 0.8))
        self.assertIsNotNone(drive.deadline)
        drive.update({"left_track": [-0.25], "right_track": [-0.25]}, 1)
        self.assertEqual(drive.twist, (-0.25, 0))
        drive.update({"left_track": [0], "right_track": [0]}, 2)
        self.assertTrue(drive.active)
        self.assertIsNone(drive.deadline)
        drive.update({"camera_pan": [-math.pi / 2]}, 9)
        self.assertEqual(drive.observation()["camera_target"], [-math.pi / 2, -0.1])

    def test_invalid_update_leaves_all_targets_and_deadline_alone(self):
        drive = control()
        drive.update({"left_track": [0.1], "right_track": [0.1]}, 0)
        before = drive.observation()
        for command in (
            {},
            None,
            ["left_track"],
            {"right_track": 1},
            {"left_track": []},
            {"bogus": [1]},
            {"track_pulse": [0, 0, 1]},
            {"camera_pan": [1, 1]},
            {"left_track": [True]},
            {"camera_pan": [math.nan]},
            {"camera_tilt": [math.inf]},
            {"camera_pan": [-2]},
            {"camera_tilt": [0.6]},
            {"right_track": [0.4]},
            {"camera_pan": [0.5], "left_track": [-0.13]},  # existing right makes this too sharp
            {"left_track": [0.25], "right_track": [0.26]},
        ):
            with self.subTest(command=command), self.assertRaises(RequestError) as caught:
                drive.update(command, 2)
            self.assertEqual(caught.exception.code, 400)
            self.assertEqual(drive.observation(), before)
            self.assertEqual(drive.deadline, DRIVE_LEASE_S)

    def test_fresh_feedback_requires_both_clocks_and_both_sources(self):
        drive = control()
        drive.odom_time = drive.joint_time = 10
        drive.odom_wall = drive.joint_wall = 9
        self.assertTrue(drive.ready(10.1, 9.2))
        self.assertFalse(drive.ready(10.1, 9.6))
        self.assertFalse(drive.ready(11, 9.2))
        self.assertFalse(drive.ready(0, 9.2))
        drive.position = None
        self.assertFalse(drive.ready(10.1, 9.2))

    def test_pulse_is_default_and_direct_manifest_carries_constraints(self):
        gym = SimpleNamespace(max_linear=0.25, max_angular=0.8, spacing=0.286, direct=control())
        pulse = SimulatorBody(gym, SHARE).manifest
        self.assertEqual([a["name"] for a in pulse["actuators"]], ["track_pulse"])
        self.assertEqual([s["name"] for s in pulse["sensors"]], ["range_scan"])
        direct = SimulatorBody(gym, SHARE, mode="direct").manifest
        axes = {a["name"]: a for a in direct["actuators"]}
        self.assertEqual(set(axes), {"left_track", "right_track", "camera_pan", "camera_tilt"})
        self.assertEqual(axes["camera_tilt"]["high"], [GEOMETRY["tilt_limits_rad"][1]])
        self.assertEqual(axes["right_track"]["constraints"]["lease_seconds"], DRIVE_LEASE_S)
        self.assertTrue({a["feedback"] for a in axes.values()} <= {s["name"] for s in direct["sensors"]})
        with self.assertRaises(ValueError):
            SimulatorBody(gym, SHARE, mode="unknown")


class GuardedMovement(unittest.TestCase):
    request = {"sequence": 1, "session": "secret", "command": {"right_track": [0.1]}}

    def setUp(self):
        try:
            from skala_sim.gym_bridge import WaypointGym
        except ModuleNotFoundError as exc:
            if exc.name != "rclpy":
                raise
            self.skipTest("source Jazzy for the gym guard tests")
        self.gym_class = WaypointGym

    def make_gym(self):
        # Use the real callbacks and a recording publisher without starting DDS or a device.
        gym = object.__new__(self.gym_class)
        gym.changed = threading.Condition()
        gym.direct = control()
        gym.sim_time = gym.direct.odom_time = gym.direct.joint_time = 1.0
        gym.last_refresh = gym.direct.odom_wall = gym.direct.joint_wall = time.monotonic()
        gym.mode_wall = gym.pose_wall = gym.last_refresh
        gym.command_timeout = 0.5
        gym.mode, gym.owner, gym.lease_tag, gym.disconnected = "gym", "secret", "public", None
        gym.sequence = gym.ack_count = 0
        gym.in_action = gym.lidar = False
        gym.scenario, gym.rate, gym.requested_rate = "open", 1, 1
        gym.pose = gym.sensor_origin = {}
        gym.scan_odometry = SimpleNamespace(observation=(1, {}, [1] * 36))
        gym.max_linear, gym.max_angular, gym.spacing = 0.25, 0.8, 0.286
        gym.drive, gym.select = Mock(), Mock()
        gym.head = {"pan": Mock(), "tilt": Mock()}
        return gym

    def test_sequence_and_owner_cannot_be_replayed_or_changed_to_pulses(self):
        gym = self.make_gym()
        self.assertNotIn("secret", str(gym.command(self.request)))
        for request in (self.request, {**self.request, "sequence": 2, "session": "public"}):
            with self.assertRaises(RequestError):
                gym.command(request)
        with self.assertRaises(RequestError):
            gym.action(dict(session="secret", sequence=2, left=0, right=0, duration=0.2))
        gym.drive.publish.assert_called_once()
        self.assertEqual(gym.sequence, 1)
        gym.direct.clear()
        with self.assertRaises(RequestError):
            gym.command({**self.request, "sequence": 2})

    def test_manual_takeover_drops_all_gym_writes(self):
        gym = self.make_gym()
        gym.command(self.request)
        gym.on_mode(SimpleNamespace(data="manual"))
        gym.refresh_direct()
        with self.assertRaises(RequestError):
            gym.stop({"session": "secret"})
        gym.select.publish.assert_not_called()
        gym.drive.publish.assert_called_once()
        gym.head["pan"].publish.assert_called_once()
        self.assertFalse(gym.direct.active)

    def test_pulse_waits_for_fresh_centered_joints_under_own_lease(self):
        gym = self.make_gym()
        gym.direct.clear()
        gym.direct.position = (0.0, 0.0)

        def samples(predicate, timeout):
            self.assertFalse(predicate())  # centered reading from the previous owner
            gym.sim_time = gym.direct.joint_time = 1.2
            gym.direct.position = (0.0, -0.1)
            self.assertFalse(predicate())
            gym.direct.position = (0.003, -0.002)
            return predicate()

        gym.changed.wait_for = samples
        with gym.changed:
            gym._center_for_pulse("secret")
        for publisher in gym.head.values():
            self.assertEqual(publisher.publish.call_args.args[0].data, 0.0)
        gym.drive.publish.assert_not_called()

    def test_new_controller_taking_over_during_centering_keeps_authority(self):
        gym = self.make_gym()
        gym.direct.clear()

        def takeover(predicate, timeout):
            gym.on_mode(SimpleNamespace(data="manual"))
            return predicate()

        gym.changed.wait_for = takeover
        with gym.changed, self.assertRaises(RequestError):
            gym._center_for_pulse("secret")
        self.assertEqual(gym.mode, "manual")
        gym.select.publish.assert_not_called()
        gym.drive.publish.assert_not_called()

    def test_timeout_disconnect_and_feedback_loss_stop_without_restarting(self):
        for cause in ("lease", "client", "guard", "mode", "odom", "joints", "scan"):
            with self.subTest(cause=cause):
                gym = self.make_gym()
                gym.command(self.request)
                if cause == "lease":
                    gym.direct.deadline = time.monotonic()
                elif cause == "client":
                    gym.disconnected = lambda: True
                elif cause == "guard":
                    gym.last_refresh -= 1
                elif cause == "mode":
                    gym.mode_wall -= 1
                elif cause == "odom":
                    gym.direct.odom_wall -= 1
                elif cause == "joints":
                    gym.direct.position = None
                else:
                    gym.scan_odometry.observation = (1, {}, [None] * 36)
                gym.refresh_direct()
                gym.refresh_direct()
                self.assertIsNone(gym.owner)
                self.assertEqual(gym.drive.publish.call_count, 2)
                last = gym.drive.publish.call_args.args[0]
                self.assertEqual((last.linear.x, last.angular.z), (0, 0))
                self.assertEqual(gym.select.publish.call_args.args[0].data, "stopped")

    def test_duplicate_joint_sample_cannot_refresh_stalled_feedback(self):
        gym = self.make_gym()
        joints = SimpleNamespace(
            header=SimpleNamespace(stamp=SimpleNamespace(sec=1, nanosec=0)),
            name=["camera_tilt_joint", "camera_pan_joint"],
            position=[-0.3, 0.4],
        )
        gym.direct.joint_wall -= 1
        gym.on_joints(joints)
        self.assertFalse(gym.direct_ready())
        joints.header.stamp.nanosec = 20000000
        gym.on_joints(joints)
        self.assertTrue(gym.direct_ready())
        self.assertEqual(gym.direct.position, (0.4, -0.3))

    def test_loss_after_dispatch_is_uncertain(self):
        gym = self.make_gym()
        body = SimulatorBody(gym, SHARE, mode="direct")
        body.token = gym.owner
        gym.drive.publish.side_effect = gym.on_applied
        body.observe = Mock(side_effect=[{}, BodyUnavailable("unavailable", "lost feedback")])
        with self.assertRaises(BodyUnavailable) as caught:
            body.execute({"left_track": [0.07]})
        self.assertEqual(caught.exception.status, "uncertain")
        gym.drive.publish.assert_called_once()


if __name__ == "__main__":
    unittest.main()
