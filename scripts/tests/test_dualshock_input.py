import os
import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
from dualshock_input import AXIS, BUTTON, EVENT, INIT, INPUT_EVENT, DualShockInput, SteeringCalibration, _control_map
from local_gamepad import stick_axis


class ReaderFixture(unittest.TestCase):
    directions = "stick"
    axes = (1, 0)  # Deliberately reversed.
    calibration = None
    address = "06:12:9c:84:0f:5f"

    def setUp(self):
        self.pad = DualShockInput("/explicit/js", directions=self.directions,
                                  steering_calibration=self.calibration)
        self.buttons = [0x131, 0x136]
        js, self.joy = os.pipe2(os.O_NONBLOCK)
        motion, self.sensor = os.pipe2(os.O_NONBLOCK)
        self.addCleanup(os.close, self.joy)
        self.sensor_writer = self.enterContext(os.fdopen(self.sensor, "wb", buffering=0))
        self.addCleanup(self.pad.close)
        self.clock = self.enterContext(patch("dualshock_input.time.monotonic", return_value=10.0))
        with patch("dualshock_input.os.open", return_value=js), \
             patch("dualshock_input._input_device", return_value=Path("/sys/fake/input/input2")), \
             patch("dualshock_input.Path.read_text", return_value=self.address + "\n"), \
             patch("dualshock_input._open_motion", return_value=motion), \
             patch("dualshock_input._read_ioctl", side_effect=self.ioctl):
            self.pad.open()

    def ioctl(self, fd, number, size):
        if number == 0x11:
            return bytes([len(self.axes)])
        if number == 0x12:
            return bytes([len(self.buttons)])
        if number == 0x32:
            return bytearray(self.axes) + bytearray(size - len(self.axes))
        return struct.pack("=512H", *self.buttons, *([0] * 510))

    def js(self, *events):
        os.write(self.joy, b"".join(EVENT.pack(0, value, kind, index)
                                    for kind, index, value in events))

    def init(self, held=0):
        self.js((BUTTON | INIT, 0, 0), (BUTTON | INIT, 1, held),
                (AXIS | INIT, 0, -32767), (AXIS | INIT, 1, -32768))

    def motion(self, microseconds, device_time):
        frame = INPUT_EVENT.pack(10, microseconds, 4, 5, device_time)
        os.write(self.sensor, frame + INPUT_EVENT.pack(10, microseconds, 0, 0, 0))


class ReaderTests(ReaderFixture):
    def test_mapped_controls_and_held_at_connection(self):
        self.init(held=1)
        self.assertFalse(self.pad.poll().ready)
        self.motion(0, 1)
        state = self.pad.poll()
        self.assertEqual((state.ready, state.held, state.forward, state.turn), (True, False, 1, 1))
        self.js((BUTTON, 1, 0), (BUTTON, 1, 1))
        self.assertFalse(self.pad.poll().held)  # Report even a short release.
        self.assertFalse(self.pad.poll().held)  # A released state must be sampled before rearming.
        self.js((BUTTON, 1, 0))
        self.assertFalse(self.pad.poll().held)
        self.js((BUTTON, 1, 1))
        self.assertTrue(self.pad.poll().held)
        self.js((BUTTON, 0, 1), (BUTTON, 0, 0))
        self.assertTrue(self.pad.poll().stop)  # Short Circle presses survive a drain.
        self.assertFalse(self.pad.poll().held)

    def test_stale_duplicate_and_dropped_reports_require_fresh_release(self):
        self.init()
        self.motion(0, 88)
        self.assertTrue(self.pad.poll().ready)
        self.js((BUTTON, 1, 1))
        self.assertTrue(self.pad.poll().held)
        self.clock.return_value = 10.195
        self.motion(195000, 88)  # Old device timestamp with a recent delivery time.
        self.assertTrue(self.pad.poll().ready)
        self.clock.return_value = 10.205
        self.assertFalse(self.pad.poll().ready)
        self.motion(205000, 90)
        self.assertFalse(self.pad.poll().held)
        self.assertTrue(self.pad.poll().ready)
        self.js((BUTTON, 1, 0))
        self.pad.poll()
        self.js((BUTTON, 1, 1))
        self.assertTrue(self.pad.poll().held)
        os.write(self.sensor, INPUT_EVENT.pack(10, 205000, 0, 3, 0))
        self.motion(205000, 91)  # Discard the frame ending the loss indication.
        self.motion(205000, 92)
        self.assertFalse(self.pad.poll().ready)
        self.assertFalse(self.pad.poll().held)

    def test_joystick_overrun_and_motion_device_disconnect(self):
        self.init()
        self.motion(0, 0)
        self.assertTrue(self.pad.poll().ready)
        self.init(held=1)
        self.assertFalse(self.pad.poll().ready)
        self.assertFalse(self.pad.poll().held)
        self.sensor_writer.close()
        with self.assertRaises(OSError):
            self.pad.poll()
        with self.assertRaisesRegex(OSError, "closed"):
            self.pad.poll()

    def test_delivering_old_reports_and_a_queued_press_cannot_arm(self):
        self.init()
        self.motion(0, 1)
        self.assertTrue(self.pad.poll().ready)
        self.clock.return_value = 10.5
        self.motion(10000, 2)
        self.js((BUTTON, 1, 1))
        self.assertFalse(self.pad.poll().ready)
        self.clock.return_value = 10.52
        self.motion(520000, 3)
        self.assertFalse(self.pad.poll().held)
        state = self.pad.poll()
        self.assertTrue(state.ready)
        self.assertFalse(state.held)


class CalibratedStickTests(ReaderFixture):
    calibration = SteeringCalibration(ReaderFixture.address.upper(), right_neutral=0.44)

    def test_steering_uses_one_neutral_interval_and_preserves_full_travel(self):
        self.init()
        self.motion(0, 1)
        for raw, expected in ((-1, -1), (-0.72, -0.5), (-0.46, -0.02/0.56),
                              (-0.44, 0), (-0.38, 0), (-0.24, 0), (0, 0), (0.12, 0),
                              (0.56, 0.5), (1, 1)):
            with self.subTest(raw=raw):
                self.js((AXIS, 1, round(-raw * 32767)))
                state = self.pad.poll()
                self.assertTrue(state.ready)
                self.assertEqual(state.forward, 1)
                self.assertAlmostEqual(stick_axis(state.turn), expected, delta=0.00004)

    def test_invalid_neutral_limits(self):
        for limit in (float("nan"), -0.1, 0, 1, 1.1):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                SteeringCalibration(self.address, limit)


class OtherControllerTests(ReaderFixture):
    calibration = SteeringCalibration("02:01:02:03:04:05", right_neutral=0.44)

    def test_different_controller_keeps_original_steering(self):
        self.init()
        self.motion(0, 1)
        self.js((AXIS, 1, 12288))
        self.assertAlmostEqual(self.pad.poll().turn, -12288 / 32767)


class DpadReaderTests(ReaderFixture):
    directions = "dpad"
    axes = (1, 0, 0x11, 0x10)
    calibration = SteeringCalibration(ReaderFixture.address, right_neutral=0.44)

    def test_analog_deflection_is_ignored_and_hat_sets_directions(self):
        self.init()  # Both stick axes fully deflected, L1 and Circle released.
        self.motion(0, 1)
        self.assertFalse(self.pad.poll().ready)  # Wait for actual hat states.
        self.js((AXIS | INIT, 2, 0), (AXIS | INIT, 3, 0))
        state = self.pad.poll()
        self.assertEqual((state.ready, state.held, state.forward, state.turn), (True, False, 0, 0))
        self.js((BUTTON, 1, 1), (AXIS, 2, -32767), (AXIS, 0, 32767), (AXIS, 1, 32767))
        state = self.pad.poll()
        self.assertEqual((state.held, state.forward, state.turn), (True, 1, 0))
        self.js((AXIS, 2, 0), (AXIS, 3, -32767))
        state = self.pad.poll()
        self.assertEqual((state.forward, state.turn), (0, 1))
        self.js((BUTTON, 0, 1), (AXIS, 3, 0))
        state = self.pad.poll()
        self.assertEqual((state.held, state.stop, state.forward, state.turn), (False, True, 0, 0))

    def test_missing_hat_is_rejected_even_with_both_stick_axes(self):
        self.axes = (1, 0, 0x10)
        with patch("dualshock_input._read_ioctl", side_effect=self.ioctl):
            with self.assertRaisesRegex(OSError, "dpad"):
                _control_map(7, "dpad")

