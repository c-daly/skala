"""Exercise the PCA9685 centering sequence without sending I2C transactions."""

from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
import camera_servos as head


class FakeRegisters:
    def __init__(self):
        self.values = bytearray(256)
        self.values[head.MODE1] = 0x11  # asleep, all-call enabled
        self.values[head.MODE2] = 0x04
        self.values[head.PRE_SCALE] = 0x1e
        for channel in range(16):
            self.values[head.LED0 + 4 * channel + 3] = head.FULL_OFF
        self.writes = []

    def read(self, *registers):
        return [self.values[i] for i in registers]

    def write(self, start, *values):
        self.writes.append((start, list(values)))
        self.values[start:start + len(values)] = bytes(values)


class TestCenter(unittest.TestCase):
    def test_alignment_step_is_bounded_and_releases_at_new_target(self):
        regs = FakeRegisters()
        with patch.object(head.time, "sleep"):
            head.trim(regs, 1, -2, 2)
        pulses = [data for reg, data in regs.writes if reg == 0x0a]
        self.assertEqual([p[2]+256*p[3]-head.NEUTRAL_TICKS for p in pulses[:-1]], [-2,-1,0,1,2])
        self.assertEqual(pulses[-1], [0, 0, 0, 16])
        self.assertTrue(all(head.full_off_outputs(regs)))

    def test_bad_trim_rejected_before_writes(self):
        regs = FakeRegisters()
        for args in [(0, 0, 5), (0, -30, -31), (1, -28, -31), (1, -30, -34),
                     (1, -96, -97), (1, -72, -74), (1, -42, -44), (1, -39, -35),
                     (1, 31, 30), (4, 0, 1)]:
            with self.assertRaises(ValueError):
                head.trim(regs, *args)
        self.assertEqual(regs.writes, [])

    def test_downward_fine_steps_release_tilt_and_preserve_pan(self):
        regs = FakeRegisters()
        with patch.object(head.time, "sleep"):
            for previous in range(-30, head.TRIM_MIN["tilt"], -1):
                head.trim(regs, 1, previous, previous - 1)
                self.assertTrue(all(head.full_off_outputs(regs)))
        self.assertTrue(all(reg in (head.MODE1, head.PRE_SCALE, 0x0a)
                            for reg, _ in regs.writes))
        self.assertEqual(regs.writes[-2][1][2:], [211, 0])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "camera.json"
            good = dict(pan=28, tilt=-96)
            head.save_trims(good, path)
            self.assertEqual(head.load_trims(path), good)
            with self.assertRaises(ValueError):
                head.save_trims(dict(pan=28, tilt=-97), path)

    def test_trim_interrupted_in_flight_releases_output(self):
        regs = FakeRegisters()
        with patch.object(head.time, "sleep", side_effect=[None, KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                head.trim(regs, 1, 0, -4)
        self.assertTrue(all(head.full_off_outputs(regs)))

    def test_trim_persistence_and_invalid_input(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "camera.json"
            self.assertEqual(head.load_trims(path), dict(pan=0, tilt=0))
            good = dict(pan=11, tilt=-3)
            head.save_trims(good, path)
            with self.assertRaises(ValueError):
                head.save_trims(dict(pan=35, tilt=1), path)
            self.assertEqual(head.load_trims(path), good)
            path.write_text('{}')
            with self.assertRaises(ValueError):
                head.load_trims(path)

    def test_centers_only_tilt_and_finishes_off(self):
        regs = FakeRegisters()
        with patch.object(head.time, "sleep") as wait:
            head.center(regs, 1)
        self.assertEqual(regs.writes, [(0, [0x11]), (0xfe, [121]), (0, [1]),
                                      (0x0a, [0, 0, 0x33, 1]), (0x0a, [0, 0, 0, 0x10])])
        self.assertEqual(wait.call_args.args, (2,))
        self.assertTrue(all(head.full_off_outputs(regs)))

    def test_preexisting_output_is_left_alone(self):
        regs = FakeRegisters()
        regs.values[head.LED0 + 4 * 7 + 3] = 1
        with self.assertRaisesRegex(RuntimeError, "full-off"):
            head.center(regs, 0)
        self.assertEqual(regs.writes, [])

    def test_interrupt_releases_the_output(self):
        regs = FakeRegisters()
        with patch.object(head.time, "sleep", side_effect=[None, KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                head.center(regs, 0)
        self.assertTrue(all(head.full_off_outputs(regs)))

    def test_nudge_is_symmetric_bounded_and_returns_to_neutral(self):
        for channel, sign in [(0, 1), (1, -1)]:
            regs = FakeRegisters()
            with patch.object(head.time, "sleep"):
                head.center(regs, channel, nudge=sign)
            pulses = [(reg, data) for reg, data in regs.writes if len(data) == 4]
            self.assertEqual({reg for reg, _ in pulses}, {head.LED0 + 4 * channel})
            steps = [data[2] + 256 * data[3] - head.NEUTRAL_TICKS for _, data in pulses[:-1]]
            self.assertEqual(steps, [sign * x for x in (0, 1, 2, 3, 4, 5, 6, 5, 4, 3, 2, 1, 0)])
            self.assertTrue(all(head.full_off_outputs(regs)))

    def test_nudge_interrupted_at_offset_turns_off(self):
        regs = FakeRegisters()
        with patch.object(head.time, "sleep", side_effect=[None] * 8 + [KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                head.center(regs, 0, nudge=1)
        self.assertTrue(all(head.full_off_outputs(regs)))

    def test_rejects_unknown_channel_or_oversized_nudge_before_writes(self):
        regs = FakeRegisters()
        for channel, sign in [(2, 1), (0, -3)]:
            with self.assertRaises(ValueError):
                head.center(regs, channel, nudge=sign)
        self.assertEqual([], regs.writes)


if __name__ == "__main__":
    unittest.main()
