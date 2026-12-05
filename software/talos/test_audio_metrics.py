"""Known-signal checks for the capture-quality measurements."""
import math
import struct
import unittest

from software.talos.audio_metrics import summarize


class AudioMetricsTests(unittest.TestCase):
    def test_silence(self):
        self.assertEqual(summarize(bytes(12800), 12), [-96, -96, -96, -96, 0, 0, 3200, 12])

    def test_stereo_levels_and_rails(self):
        data = struct.pack("<hhhh", 16384, -32768, -16384, 32767)
        result = summarize(data, -2)
        self.assertAlmostEqual(result[0], -6.020599913)
        self.assertAlmostEqual(result[2], -6.020599913)
        self.assertEqual(result[3:], [0, 0, 1, 2, -2])

    def test_sine_rms(self):
        samples = [round(16384 * math.sin(2 * math.pi * i / 100)) for i in range(100)]
        result = summarize(b"".join(struct.pack("<hh", s, 0) for s in samples), 0)
        self.assertAlmostEqual(result[0], -9.0309, places=3)
        self.assertEqual(result[1], -96)

    def test_incomplete_frames(self):
        for data in (b"", b"\0", b"\0\0"):
            with self.assertRaises(ValueError):
                summarize(data, 0)


if __name__ == "__main__":
    unittest.main()
