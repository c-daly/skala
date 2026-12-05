"""PCM16 window statistics for capture inspection (not calibrated loudness)."""

import math
import struct


FIELDS = (
    "left_rms_dbfs", "right_rms_dbfs", "left_peak_dbfs", "right_peak_dbfs",
    "left_clipped_fraction", "right_clipped_fraction", "window_frames",
    "estimated_delivery_lag_ms",
)


def summarize(data: bytes, lag_ms: float) -> list[float]:
    """Summarize interleaved little-endian stereo; silence floors at -96 dBFS.

    Clipping means samples reaching either PCM rail. Analog clipping below
    those rails cannot be detected here. Lag is relative to the publisher's
    estimated sample clock, not a hardware acquisition timestamp.
    """
    if not data or len(data) % 4:
        raise ValueError("Expected complete stereo PCM16 frames")
    frames = len(data) // 4
    squares, peaks, clipped = [0, 0], [0, 0], [0, 0]
    for pair in struct.iter_unpack("<hh", data):
        for channel, sample in enumerate(pair):
            squares[channel] += sample * sample
            peaks[channel] = max(peaks[channel], abs(sample))
            clipped[channel] += sample in (-32768, 32767)

    def dbfs(amplitude: float) -> float:
        return max(-96.0, 20 * math.log10(amplitude / 32768)) if amplitude else -96.0

    return [*(dbfs(math.sqrt(n / frames)) for n in squares),
            *(dbfs(n) for n in peaks), *(n / frames for n in clipped),
            float(frames), float(lag_ms)]
