#!/usr/bin/env python3
"""Measure scene displacement relative to the first live camera frame, in RAM.

Source config/robot/ros-env.bash and run with system Python on the Pi.
This is a passive observer. Keep the base and scene stationary. Positive
displacements are right/down in the image, not measured joint angles.
"""
import argparse
import time
from statistics import median

import cv2
import numpy as np


def displacement(reference, frame):
    """Robust displacement near image center, or None if tracking is unreliable."""
    if reference.shape != frame.shape:
        return None
    start = cv2.goodFeaturesToTrack(reference, 180, 0.01, 16, blockSize=7)
    if start is None or len(start) < 16:
        return None
    # A small rotation can translate the scene by several dozen pixels.
    # Seed local tracking from a coarse whole-frame shift in that case.
    height, width = reference.shape
    shift, score = cv2.phaseCorrelate(cv2.resize(reference, None, fx=.5, fy=.5).astype(np.float32),
                                     cv2.resize(frame, None, fx=.5, fy=.5).astype(np.float32))
    guess = start.copy()
    if score > 0.08 and np.all(np.isfinite(shift)):
        guess += 2 * np.asarray(shift, dtype=np.float32)
    opts = dict(winSize=(23, 23), maxLevel=3, flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
    end, ok, _ = cv2.calcOpticalFlowPyrLK(reference, frame, start, guess, **opts)
    back, valid, _ = cv2.calcOpticalFlowPyrLK(frame, reference, end, start.copy(), **opts)
    good = (ok & valid).ravel().astype(bool) & (np.linalg.norm(start - back, axis=2).ravel() < 1.5)
    if good.sum() < max(16, 0.35 * len(start)):
        return None
    a, b = start[good, 0], end[good, 0]
    transform, mask = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=3.0)
    if transform is None or mask.sum() < max(12, 0.55 * len(a)):
        return None
    span = np.ptp(a[mask.ravel().astype(bool)], axis=0)
    if span[0] < width / 3 or span[1] < height / 3:
        return None
    center = np.array([width / 2, height / 2])
    dx, dy = transform @ np.append(center, 1) - center
    return float(dx), float(dy), int(mask.sum())


def watch(seconds):
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import CompressedImage

    cv2.setNumThreads(1)
    rclpy.init(args=[])
    node = rclpy.create_node("skala_camera_motion_observer")
    reference = None
    begin = None
    last_sample = 0
    window = []

    def sample(msg):
        nonlocal reference, begin, last_sample
        now = time.monotonic()
        stamp = msg.header.stamp
        if abs(time.time() - (stamp.sec + stamp.nanosec * 1e-9)) > 0.4:
            return
        if now - last_sample < 0.09:
            return
        last_sample = now
        frame = cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_GRAYSCALE)
        if frame is None:
            return
        if reference is None:
            reference, begin = frame, now
            return
        shift = displacement(reference, frame)
        if shift is not None:
            window.append(shift)

    node.create_subscription(CompressedImage, "/camera/image_raw/compressed", sample,
                             qos_profile_sensor_data)
    deadline = time.monotonic() + 5
    next_report = 0.5
    failed = False
    try:
        while begin is None and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
        if begin is None:
            raise SystemExit("No recent camera frame")
        while next_report <= seconds:
            while time.monotonic() - begin < next_report:
                rclpy.spin_once(node, timeout_sec=0.05)
            if len(window) < 2:
                print(f"{next_report:4.1f}s  insufficient matches", flush=True)
                failed = True
            else:
                dx, dy, count = map(median, zip(*window))
                print(f"{next_report:4.1f}s  dx={dx:+6.1f}  dy={dy:+6.1f} px  "
                      f"matches={count:.0f}", flush=True)
            window.clear()
            next_report += 0.5
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, choices=range(1, 61), default=8, metavar="1..60")
    raise SystemExit(watch(parser.parse_args().seconds))
