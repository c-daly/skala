"""Publish the Pi's WM8960 stereo microphone as Foxglove RawAudio."""

import os
import subprocess
import sys
from array import array

import rclpy
from foxglove_msgs.msg import RawAudio
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Float64MultiArray, MultiArrayDimension

try:
    from .audio_metrics import FIELDS, summarize
except ImportError:
    from audio_metrics import FIELDS, summarize


SAMPLE_RATE = 16_000
CHANNELS = 2
BLOCK_FRAMES = 320
BLOCK_BYTES = BLOCK_FRAMES * CHANNELS * 2
BLOCK_NS = BLOCK_FRAMES * 1_000_000_000 // SAMPLE_RATE


def main() -> int:
    rclpy.init()
    node = rclpy.create_node("skala_wm8960_audio")
    publisher = node.create_publisher(RawAudio, "/audio/raw", qos_profile_sensor_data)
    metrics = node.create_publisher(Float64MultiArray, "/audio/metrics", qos_profile_sensor_data)
    device = os.environ.get("AUDIO_DEVICE", "plughw:CARD=wm8960soundcard,DEV=0")
    command = [
        "arecord", "-q", "-D", device, "-t", "raw", "-f", "S16_LE",
        "-r", str(SAMPLE_RATE), "-c", str(CHANNELS),
        f"--period-size={BLOCK_FRAMES}", "-",
    ]

    try:
        with subprocess.Popen(command, stdout=subprocess.PIPE) as capture:
            next_start_ns = None
            window = bytearray()
            try:
                while rclpy.ok():
                    data = capture.stdout.read(BLOCK_BYTES)
                    if len(data) != BLOCK_BYTES:
                        if not rclpy.ok():
                            break
                        raise RuntimeError("ALSA capture ended during an audio block")
                    if not rclpy.ok():
                        break

                    # Anchor to the first read and advance by captured samples.
                    # This estimates timing for live playback, including when
                    # the kernel delivers several blocks in a single burst.
                    if next_start_ns is None:
                        next_start_ns = node.get_clock().now().nanoseconds - BLOCK_NS
                    message = RawAudio(
                        data=array("B", data), format="pcm-s16",
                        sample_rate=SAMPLE_RATE, number_of_channels=CHANNELS,
                    )
                    message.timestamp.sec, message.timestamp.nanosec = divmod(next_start_ns, 1_000_000_000)
                    publisher.publish(message)
                    next_start_ns += BLOCK_NS
                    window.extend(data)
                    if len(window) >= BLOCK_BYTES * 10:
                        lag_ms = (node.get_clock().now().nanoseconds - next_start_ns) / 1e6
                        summary = Float64MultiArray(data=summarize(window, lag_ms))
                        summary.layout.dim = [MultiArrayDimension(
                            label=",".join(FIELDS), size=len(FIELDS), stride=len(FIELDS),
                        )]
                        metrics.publish(summary)
                        window.clear()
            finally:
                if capture.poll() is None:
                    capture.terminate()
                    try:
                        capture.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        capture.kill()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError) as error:
        print(f"WM8960: {error}", file=sys.stderr)
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
