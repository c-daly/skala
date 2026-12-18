import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
from dualshock_input import ControllerState
from local_gamepad import LocalGamepad
from opencr_usb import Status
from remote_drive import track_goals


class FakeReader:
    def __init__(self):
        self.present = True
        self.opened = False
        self.state = ControllerState(ready=True)

    def open(self):
        if not self.present:
            raise OSError("gamepad disconnected")
        self.opened = True

    def poll(self):
        if not self.opened or not self.present:
            raise OSError("gamepad disconnected")
        return self.state

    def close(self):
        self.opened = False


class FakeDrive:
    def __init__(self):
        self.phase = "disarmed"
        self.arm_count = 0
        self.commands = []

    def arm(self, status, last_status, now):
        self.arm_count += 1
        self.phase = "ready"

    def disarm(self, reason):
        self.phase = "disarmed"

    def command(self, forward, yaw, other_axes, received, now):
        if self.phase != "ready":
            raise AssertionError("Sent a velocity command while the drive was disarmed")
        self.commands.append((forward, yaw))


class LocalGamepadTests(unittest.TestCase):
    def setUp(self):
        self.reader = FakeReader()
        self.drive = FakeDrive()
        self.pad = LocalGamepad(self.reader, self.drive, lambda _: None)
        self.addCleanup(self.pad.close)
        self.now = 10.0

    def tick(self, **controls):
        self.now += 0.06
        self.reader.state = replace(self.reader.state, **controls)
        armed = self.drive.phase == "ready"
        self.pad.tick(Status(armed, True, False, "simulated"), self.now, self.now)

    def arm(self):
        prior = self.drive.arm_count
        self.tick(held=False, stop=False, forward=0, turn=0, ready=True)
        self.tick(held=True)
        self.assertEqual(self.drive.arm_count, prior + 1)
        self.assertEqual(self.drive.phase, "ready")

    def test_initially_held_and_deflected_press_require_release(self):
        self.tick(held=True)
        self.tick()
        self.assertEqual(self.drive.arm_count, 0)
        self.tick(held=False)
        self.tick(held=True, turn=0.8)
        self.tick(turn=0)
        self.assertEqual(self.drive.arm_count, 0)
        self.assertFalse(self.drive.commands)
        self.arm()

    def test_neutral_released_sample_required_on_start(self):
        self.tick(held=False, forward=1)
        self.tick(held=True, forward=0)
        self.assertEqual(self.drive.arm_count, 0)
        self.arm()

    def test_signed_track_goals_for_forward_and_left_and_all_stick_corners(self):
        self.arm()
        self.tick(forward=1.0)
        forward, yaw = self.drive.commands[-1]
        self.assertGreater(forward, 0)
        self.assertAlmostEqual(yaw, 0)
        # Real mixing uses ID 2 for left-forward and ID 1 for right-reverse.
        right, left = track_goals(forward, yaw, (2, -1))
        self.assertEqual((right, left), (-9, 9))
        self.tick(forward=0, turn=1.0)
        forward, yaw = self.drive.commands[-1]
        self.assertAlmostEqual(forward, 0)
        self.assertGreater(yaw, 0)
        right, left = track_goals(forward, yaw, (2, -1))
        self.assertLess(right, 0)
        self.assertLess(left, 0)
        for y in (-1, 1):
            for x in (-1, 1):
                with self.subTest(forward=y, turn=x):
                    self.tick(forward=y, turn=x)
                    goals = track_goals(*self.drive.commands[-1], (2, -1))
                    self.assertLessEqual(max(map(abs, goals)), 9)

    def test_release_and_circle_stop_before_another_command(self):
        self.arm()
        self.tick(forward=1)
        self.tick(held=False)
        self.assertEqual(self.drive.phase, "disarmed")
        self.arm()
        self.tick(forward=1)
        self.tick(stop=True)
        self.assertEqual(self.drive.phase, "disarmed")
        self.tick(stop=False, forward=0)
        self.tick()
        self.assertEqual(self.drive.arm_count, 2)
        self.arm()

    def test_stale_input_and_drive_fault_each_require_a_fresh_edge(self):
        self.arm()
        self.tick(forward=1)
        self.tick(ready=False)
        self.assertEqual(self.drive.phase, "disarmed")
        self.tick(ready=True, forward=0)
        self.assertEqual(self.drive.arm_count, 1)
        self.arm()
        self.drive.disarm("simulated OpenCR fault")
        self.tick()
        self.tick()
        self.assertEqual(self.drive.arm_count, 2)
        self.arm()

    def test_disconnect_reconnect_while_held_requires_release(self):
        self.arm()
        self.tick(forward=1)
        self.reader.present = False
        self.tick()
        self.assertEqual(self.drive.phase, "disarmed")
        self.reader.present = True
        self.now += 10
        self.tick(forward=0)
        self.tick()
        self.assertTrue(self.reader.opened)
        self.assertEqual(self.drive.arm_count, 1)
        self.arm()

    def test_release_during_opencr_arm_handshake_disarms(self):
        self.arm()
        self.drive.phase = "powering"
        self.tick(held=False)
        self.assertEqual(self.drive.phase, "disarmed")

    def test_close_disarms_and_releases_reader(self):
        self.arm()
        self.tick(forward=1)
        self.pad.close()
        self.assertEqual(self.drive.phase, "disarmed")
        self.assertFalse(self.reader.opened)


if __name__ == "__main__":
    unittest.main()
