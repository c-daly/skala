#!/usr/bin/env python3
"""Attended BNO085 calibration. Use the robot's BNO085 venv and ROS environment.

The regular publisher must release its lock first. Enter 'status' to inspect
the last two seconds, 'poses' for steady holds, 'save' to request one DCD
save after the motions, or 'quit'. No audio, pictures or raw logs are saved.
"""
import fcntl
import math
import os
from collections import deque
from pathlib import Path
import select
from statistics import fmean, pstdev
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "software/talos"))
from adafruit_bno08x import BNO_REPORT_GAME_ROTATION_VECTOR as GAME
from bno085_imu import ACCEL, BUS, GYRO, MAG, REPORTS, ExtendedI2C, ReportReader


def angle(a, b):
    ratio = sum(x*y for x, y in zip(a, b)) / (math.hypot(*a) * math.hypot(*b))
    return math.degrees(math.acos(max(-1., min(1., ratio))))


class Monitor:
    def __init__(self):
        self.start = time.monotonic()
        self.samples = {r: deque(maxlen=320) for r in REPORTS}
        self.poses = []
        self.saved = False

    def receive(self, report, _stamp_ns, accuracy, values):
        self.samples[report].append((time.monotonic(), accuracy, values))

    def window(self, now, seconds):
        result = {}
        for report, queue in self.samples.items():
            rows = [row for row in queue if row[0] >= now - seconds]
            if (len(rows) < 10 or now - rows[-1][0] > .2 or
                    rows[-1][0] - rows[0][0] < seconds * .8):
                return None
            columns = list(zip(*(r[2] for r in rows)))
            result[report] = (tuple(map(fmean, columns)), math.hypot(*map(pstdev, columns)),
                              min(r[1] for r in rows), len(rows)/seconds)
        return result

    @staticmethod
    def still(w):
        return (w and 9.1 < math.hypot(*w[ACCEL][0]) < 10.5 and w[ACCEL][1] < .30
                and math.hypot(*w[GYRO][0]) < .09 and w[GYRO][1] < .10)

    def observe(self, now):
        w = self.window(now, 1.25)
        if not self.still(w):
            return
        g = w[ACCEL][0]
        if all(angle(g, pose) >= 32. for _, pose in self.poses):
            self.poses.append((now - self.start, g))
            self.print_pose(len(self.poses), *self.poses[-1])

    def print_pose(self, index, seconds, g):
        tilt = angle(self.poses[0][1], g)
        print(f"hold {index} at {seconds:.1f}s, tilt from first {tilt:.1f} deg, "
              f"accel {tuple(round(x, 3) for x in g)}")

    def status(self, now, verbose=False):
        w = self.window(now, 2.)
        if not w:
            print("Waiting for fresh reports", {REPORTS[k]: len(v) for k, v in self.samples.items()})
            return
        quality = " ".join(f"{REPORTS[r]}={w[r][2]}" for r in REPORTS)
        print(f"{now-self.start:.0f}s, {len(self.poses)} holds, "
              f"mag {w[MAG][3]:.1f}Hz {math.hypot(*w[MAG][0]):.1f}uT, "
              f"{'steady' if self.still(w) else 'moving'}, {quality}")
        if verbose:
            for r, (v, spread, _, rate) in w.items():
                print(f"{REPORTS[r]} {rate:.1f}Hz mean {tuple(round(x, 5) for x in v)} "
                      f"norm {math.hypot(*v):.5f} spread {spread:.5f}")

    def ready(self, now):
        # CEVA 1000-4044. Hold counts and stillness are local sanity checks.
        w = self.window(now, 3.)
        return bool(not self.saved and len(self.poses) >= 4 and self.still(w)
                    and w[MAG][3] >= 45 and min(w[r][2] for r in (MAG, ACCEL)) >= 2)


class CalibrationReader(ReportReader):
    flags = None

    def _handle_command_response(self, report):
        super()._handle_command_response(report)
        if report[2] == 0x07 and report[5] == 0:
            self.flags = tuple(report[6:11])

    def check_calibration(self):
        self.flags = None
        _ = self.calibration_status
        print("ME flags (accel, in-hand gyro, mag, planar, table)", self.flags)
        if not self.flags or self.flags[0] != 1 or self.flags[2] != 1:
            raise RuntimeError("Accelerometer and magnetic calibration not confirmed enabled")


def run(bus):
    monitor = Monitor()
    sensor = CalibrationReader(bus, time.time_ns, monitor.receive)
    sensor.enable_feature(GAME, report_interval=20_000)
    sensor.enable_feature(MAG, report_interval=20_000)
    # Leave in-hand gyro tracking disabled on the robot. Tabletop zero-rate
    # calibration runs when stable. Read the actual flags before asking for motion.
    sensor.check_calibration()
    print("Started. Accuracy codes 0 unreliable, 1 low, 2 medium, 3 high.")
    last_print = last_check = monitor.start = time.monotonic()
    while True:
        sensor._process_available_packets(max_packets=8)
        now = time.monotonic()
        if now - last_check >= .25:
            monitor.observe(now)
            last_check = now
        if now - last_print >= 15:
            monitor.status(now)
            last_print = now
        if not select.select([sys.stdin], [], [], .002)[0]:
            continue
        line = sys.stdin.readline()
        command = line.strip()
        if not line or command == "quit":
            break
        if command == "poses":
            for i, (seconds, g) in enumerate(monitor.poses, 1):
                monitor.print_pose(i, seconds, g)
        elif command == "save":
            if monitor.ready(now):
                sensor.save_calibration_data()
                monitor.saved = True
                print("BNO085 acknowledged Save DCD Now.")
            else:
                print("Save skipped. Need four distinct holds, three steady seconds, "
                      "50 Hz magnetometer and medium or high accel/mag. Save only once.")
        elif command != "status":
            print("Commands: status, poses, save, quit")
        monitor.status(time.monotonic(), verbose=True)


def main():
    lock_dir = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    with (lock_dir / "skala-sensor-imu.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("IMU in use. Stop the IMU publisher or close the other monitor first.")
        bus = ExtendedI2C(BUS)
        try:
            run(bus)
        finally:
            bus.deinit()


if __name__ == "__main__":
    main()
