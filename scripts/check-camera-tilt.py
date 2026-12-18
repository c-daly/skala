#!/usr/bin/env python3
"""Attended test of a small amount of travel below Skala's saved bench level.

Source config/robot/ros-env.bash and use system Python. Without --run this
only reads hardware and checks the live scene. No captures or trim changes.
"""
import argparse
import fcntl
import math
import os
from pathlib import Path
import runpy
import signal
from statistics import median
import sys
import time

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "software/talos"))
import camera_servos as head

displacement = runpy.run_path(str(HERE / "check-camera-motion.py"))["displacement"]
LEVEL = 211
LOWEST = 205  # 1,000.4 us nominal. Test envelope only, not a mechanical stop.
TILT = head.AXES["tilt"]


class Scene:
    """Fresh ROS frames only. Measure after pulses stop and the head settles."""

    def __init__(self, node):
        from rclpy.qos import QoSProfile, ReliabilityPolicy
        from sensor_msgs.msg import CompressedImage, CameraInfo
        self.node = node
        self.image = None
        self.info = None
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        node.create_subscription(CompressedImage, "/camera/image_raw/compressed",
                                 lambda m: setattr(self, "image", m), qos)
        node.create_subscription(CameraInfo, "/camera/camera_info",
                                 lambda m: setattr(self, "info", m), qos)

    @staticmethod
    def stamp(msg):
        return msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9

    def frame(self, timeout=1.0):
        import rclpy
        start, deadline = time.time(), time.monotonic() + timeout
        while time.monotonic() < deadline:
            rclpy.spin_once(self.node, timeout_sec=.05)
            msg = self.image
            if msg is None or self.info is None or self.stamp(msg) <= start:
                continue
            if max(abs(time.time() - self.stamp(m)) for m in (msg, self.info)) > .25:
                continue
            frame = cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_GRAYSCALE)
            if (frame is None or frame.shape != (600, 800) or
                    (self.info.height, self.info.width) != frame.shape or
                    self.info.header.frame_id != msg.header.frame_id or
                    not math.isfinite(self.info.k[4]) or self.info.k[4] <= 0):
                raise RuntimeError("Unexpected image or camera calibration")
            return frame
        raise RuntimeError("No fresh camera data")

    def baseline(self):
        self.reference = self.frame(6)
        x, y = self.read()
        if max(abs(x), abs(y)) > 1.5:
            raise RuntimeError("Scene moved before test")
        self.fy = self.info.k[4]
        print(f"Stable live view, fy={self.fy:.1f} px", flush=True)

    def read(self):
        samples = [displacement(self.reference, self.frame()) for _ in range(3)]
        if any(s is None for s in samples):
            raise RuntimeError("Lost scene tracking")
        xs, ys, _ = zip(*samples)
        if max(max(xs)-min(xs), max(ys)-min(ys)) > 2.5:
            raise RuntimeError("Scene did not settle")
        return median(xs), median(ys)


def preflight(regs, saved):
    if head.NEUTRAL_TICKS + saved["tilt"] != LEVEL:
        raise RuntimeError("This test requires the verified 211-count level setting")
    mode, mode2, prescale = regs.read(head.MODE1, head.MODE2, head.PRE_SCALE)
    if (mode & (head.EXTCLK | head.SLEEP) or mode2 != 0x04 or prescale != 121 or
            not all(head.full_off_outputs(regs))):
        raise RuntimeError("Expected running 50 Hz PCA9685 and all outputs disabled")


def pulse(regs, counts):
    if type(counts) is not int or not LOWEST <= counts <= LEVEL:
        raise ValueError("Command outside test range")
    if not all(head.full_off_outputs(regs)):
        raise RuntimeError("Unexpected active channel")
    try:
        head.set_output(regs, TILT, counts)
        time.sleep(.28)
    finally:
        head.set_output(regs, TILT, 0)
    if not all(head.full_off_outputs(regs)):
        raise RuntimeError("An output is still enabled")
    time.sleep(.15)


def probe(regs, scene):
    """Take one small step at a time, stopping on unexpected observations."""
    start_x, start_y = scene.read()
    if max(abs(start_x), abs(start_y)) > 1.5:
        raise RuntimeError("Scene moved before first command")
    pulse(regs, LEVEL)
    x0, y0 = scene.read()
    print(f"Level recheck dx={x0:+.1f} dy={y0:+.1f} px", flush=True)
    if max(abs(x0), abs(y0)) > 8:
        raise RuntimeError("Saved level was not repeatable. Test stopped at level")
    previous = best = 0.
    last = LEVEL
    confirmed = LEVEL
    for counts in range(LEVEL - 1, LOWEST - 1, -1):
        pulse(regs, counts)
        last = counts
        x, y = scene.read()
        down = y0 - y
        print(f"Down {counts} counts, scene dx={x-x0:+.1f} dy={-down:+.1f} px", flush=True)
        if abs(x-x0) > 5 or down-previous > 20 or down-previous < -2:
            raise RuntimeError("Unexplained movement. Stopped with pulses off")
        if down - best >= 1.5:
            confirmed, best = counts, down
        elif confirmed - counts >= 2:
            print("No measurable progress for two steps. Ending descent.", flush=True)
            break
        previous = down
    print(f"Confirmed {confirmed} counts, {best:.1f} px, "
          f"estimated {math.degrees(math.atan2(best, scene.fy)):.2f} degrees below level",
          flush=True)
    for counts in range(last + 1, LEVEL + 1):
        pulse(regs, counts)
        x, y = scene.read()
        down = y0 - y
        print(f"Return {counts} counts, scene dx={x-x0:+.1f} dy={-down:+.1f} px", flush=True)
        if abs(x-x0) > 5 or down-previous > 3 or down-previous < -20:
            raise RuntimeError("Unexpected movement on return. Pulses off")
        previous = down
    print(f"Level command restored. Scene dy={-previous:+.1f} px relative to the start.", flush=True)
    return confirmed, best, previous


def main():
    import rclpy
    from rclpy.signals import SignalHandlerOptions
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="attended tilt test with cutoff in reach")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    lock_dir = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    regs = head.Registers()
    with (lock_dir / "skala-camera-servos.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        preflight(regs, head.load_trims())
        rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
        node = rclpy.create_node("skala_tilt_test")
        try:
            scene = Scene(node)
            scene.baseline()
            if args.run:
                print("Tilt only. Starting in three seconds.", flush=True)
                time.sleep(3)
                preflight(regs, head.load_trims())
                probe(regs, scene)
            else:
                print("Read-only check passed. No pulses sent.")
        finally:
            node.destroy_node()
            rclpy.try_shutdown()
            if not all(head.full_off_outputs(regs)):
                raise RuntimeError("Check controller immediately. Cut 5 V power")
            print("All servo pulses confirmed off.", flush=True)


if __name__ == "__main__":
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, head.interrupt)
    main()
