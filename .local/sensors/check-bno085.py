"""Observe BNO085 SHTP reports after the breakout has been connected."""
import argparse
from collections import deque
from datetime import datetime, timezone
from importlib.metadata import version
import json
import math
from pathlib import Path
import signal
import time

from adafruit_extended_bus import ExtendedI2C
from adafruit_bno08x import (
    BNO_REPORT_ACCELEROMETER, BNO_REPORT_GYROSCOPE,
    BNO_REPORT_LINEAR_ACCELERATION, BNO_REPORT_ROTATION_VECTOR,
)
from adafruit_bno08x.i2c import BNO08X_I2C

REPORTS = {
    BNO_REPORT_ACCELEROMETER: "accel_mps2",
    BNO_REPORT_GYROSCOPE: "gyro_rad_s",
    BNO_REPORT_LINEAR_ACCELERATION: "linear_accel_mps2",
    BNO_REPORT_ROTATION_VECTOR: "quaternion_xyzw",
}


class ReportReader(BNO08X_I2C):
    # In the installed Adafruit library v1.3.4 this callback is invoked for
    # each parsed hardware report, including multiple reports in one bus packet.
    def __init__(self, bus, address):
        self.samples = None
        super().__init__(bus, address=address)

    def begin_capture(self):
        self.samples = {name: [] for name in REPORTS.values()}
        self.recent = {rid: deque(maxlen=8) for rid in REPORTS}
        self.start = time.monotonic()

    def _process_report(self, rid, data):
        super()._process_report(rid, data)
        if self.samples is None or rid not in REPORTS:
            return
        seq = data[1]
        if seq in self.recent[rid]:
            return
        self.recent[rid].append(seq)
        self.samples[REPORTS[rid]].append({
            "host_rx_s": round(time.monotonic()-self.start, 6),
            "seq": seq, "accuracy": data[2] & 3, "value": list(self._readings[rid]),
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bus", type=int, default=1)
    parser.add_argument("--address", type=lambda x: int(x, 0), choices=(0x4a, 0x4b), default=0x4a)
    parser.add_argument("--seconds", type=int, choices=range(1, 61), default=8, metavar="1..60")
    parser.add_argument("--output", type=Path, help="optional JSON report and individual samples")
    args = parser.parse_args()
    if args.bus < 0:
        parser.error("--bus must be non-negative")

    def timeout(signum, frame):
        raise SystemExit("BNO085 initialization or capture timed out")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(args.seconds + 25)
    bus = ExtendedI2C(args.bus)
    try:
        imu = ReportReader(bus, args.address)
        for rid in REPORTS:
            imu.enable_feature(rid, report_interval=50_000)
        imu.begin_capture()
        deadline = imu.start + args.seconds
        next_print = imu.start + 2
        while time.monotonic() < deadline:
            imu._process_available_packets(max_packets=5)
            if time.monotonic() >= next_print:
                print("Received reports", {k: len(v) for k,v in imu.samples.items()}, flush=True)
                next_print += 2
            time.sleep(.002)
        duration = time.monotonic() - imu.start
        summary = {"utc": datetime.now(timezone.utc).isoformat(), "bus": args.bus,
                   "address": hex(args.address), "driver": version("adafruit-circuitpython-bno08x"),
                   "requested_hz_per_report": 20, "duration_s": round(duration, 3), "reports": {}}
        for name, samples in imu.samples.items():
            last = samples[-1] if samples else None
            summary["reports"][name] = {
                "count": len(samples), "delivered_reports_hz": round(len(samples)/duration, 2),
                "last": last, "last_norm": round(math.hypot(*last["value"]), 5) if last else None,
            }
        print(json.dumps(summary, indent=2), flush=True)
        if args.output:
            with args.output.open("x") as out:
                json.dump(dict(summary, samples=imu.samples), out)
                out.write("\n")
        return int(any(len(s) < 2 for s in imu.samples.values()))
    finally:
        bus.deinit()
        signal.alarm(0)


if __name__ == "__main__":
    raise SystemExit(main())
