"""Exercise the attended tilt check using fake registers and observations."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, patch

if __package__:
    from .test_camera_servos import FakeRegisters
else:
    from test_camera_servos import FakeRegisters

try:
    tilt = runpy.run_path(str(Path(__file__).resolve().parents[1] / "check-camera-tilt.py"))
except ModuleNotFoundError as error:
    if error.name not in ("cv2", "numpy"):
        raise
    tilt = None


@unittest.skipIf(tilt is None, "requires OpenCV and NumPy")
class TestTiltProbe(unittest.TestCase):
    def setUp(self):
        self.regs = FakeRegisters()
        self.head = tilt["head"]
        self.regs.values[self.head.MODE1] = 1
        self.regs.values[self.head.PRE_SCALE] = 121
        self.enterContext(patch.object(tilt["time"], "sleep"))
        self.enterContext(patch("builtins.print"))

    def readings(self, *values):
        return Mock(fy=1173., read=Mock(side_effect=values))

    def pulses(self):
        commands = []
        for reg, raw in self.regs.writes:
            self.assertEqual(reg, self.head.LED0 + 4)
            if not raw[3] & 0x10:
                commands.append(raw[2] + 256 * raw[3])
        self.assertTrue(all(self.head.full_off_outputs(self.regs)))
        return commands

    def test_only_tilt_with_bounded_return_and_no_calibration_writes(self):
        path = [211, 210, 209, 208, 207, 206, 205, 206, 207, 208, 209, 210, 211]
        with patch.object(self.head, "save_trims") as save:
            result = tilt["probe"](self.regs, self.readings((0, 0), *((0, (v-211)*6) for v in path)))
        save.assert_not_called()
        self.assertEqual(self.pulses(), path)
        self.assertEqual(result, (205, 36, 0))

    def test_stalled_scene_ends_descent_early(self):
        result = tilt["probe"](self.regs, self.readings(*([(0, 0)] * 6)))
        self.assertEqual(self.pulses(), [211, 210, 209, 210, 211])
        self.assertEqual(result, (211, 0, 0))

    def test_saves_no_correction_when_the_image_does_not_return(self):
        shifts = [0, -10.2, -19.5, -28.9, -38.1, -39.6, -44.2,
                  -44., -44., -43.7, -42.5, -40.8, -32.]
        with patch.object(self.head, "save_trims") as save:
            result = tilt["probe"](self.regs, self.readings((0, 0), *((0, y) for y in shifts)))
        self.assertEqual(result, (205, 44.2, 32.))
        self.assertEqual(self.pulses()[-1], 211)
        save.assert_not_called()

    def test_moving_scene_or_failed_level_check_blocks_descent(self):
        with self.assertRaises(RuntimeError):
            tilt["probe"](self.regs, self.readings((4, 0)))
        self.assertEqual(self.pulses(), [])
        with self.assertRaises(RuntimeError):
            tilt["probe"](self.regs, self.readings((0, 0), (0, 12)))
        self.assertEqual(self.pulses(), [211])

    def test_stale_or_wrong_way_ends_pulses(self):
        for sample in [RuntimeError("lost video"), (0, 12), (0, -35), (8, -1)]:
            self.regs.writes.clear()
            with self.assertRaises(RuntimeError):
                tilt["probe"](self.regs, self.readings((0, 0), (0, 0), sample))
            self.assertEqual(self.pulses(), [211, 210])

    def test_no_output_when_start_position_or_hardware_is_wrong(self):
        for count in (204, 212, 0):
            with self.assertRaises(ValueError):
                tilt["pulse"](self.regs, count)
        tilt["preflight"](self.regs, {"tilt": -96})
        with self.assertRaises(RuntimeError):
            tilt["preflight"](self.regs, {"tilt": -95})
        self.regs.values[self.head.LED0+3] = 0
        with self.assertRaises(RuntimeError):
            tilt["preflight"](self.regs, {"tilt": -96})
        self.assertEqual(self.regs.writes, [])

    def test_interrupted_pulse_turns_off(self):
        with patch.object(tilt["time"], "sleep", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                tilt["pulse"](self.regs, 210)
        self.assertEqual(self.pulses(), [210])
