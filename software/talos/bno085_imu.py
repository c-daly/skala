"""Publish live SH-2 motion reports from the Pi's I2C BNO085."""

import math
import time
from collections import deque

import rclpy
from adafruit_bno08x import (
    BNO_REPORT_ACCELEROMETER as ACCEL,
    BNO_REPORT_GYROSCOPE as GYRO,
    BNO_REPORT_LINEAR_ACCELERATION as LINEAR,
    BNO_REPORT_MAGNETOMETER as MAG,
    BNO_REPORT_ROTATION_VECTOR as ROTATION,
    _separate_batch,
)
from adafruit_bno08x.i2c import BNO08X_I2C
from adafruit_extended_bus import ExtendedI2C
from builtin_interfaces.msg import Time
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Quaternion, Vector3, Vector3Stamped
from rclpy.executors import ExternalShutdownException
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, MagneticField
from std_msgs.msg import Header


BUS, ADDRESS = 1, 0x4A
INTERVAL_US = 50_000
REPORTS = {ACCEL: "acceleration", GYRO: "gyro", ROTATION: "orientation",
           LINEAR: "linear_acceleration", MAG: "magnetic_field"}
IMU_REPORTS = (ACCEL, GYRO, ROTATION)
ACCURACY = ("unreliable", "low", "medium", "high")


class ReportReader(BNO08X_I2C):
    """Decode batches in wire order and deliver each new report exactly once."""

    def __init__(self, bus, now_ns, on_sample):
        self.now_ns = now_ns
        self.on_sample = None
        self.recent = {report: deque(maxlen=8) for report in REPORTS}
        super().__init__(bus, address=ADDRESS)
        for report in REPORTS:
            self.enable_feature(report, report_interval=INTERVAL_US)
        self.on_sample = on_sample

    def _handle_packet(self, packet):
        if self.on_sample is None or packet.channel_number not in (3, 4):
            return super()._handle_packet(packet)

        # SH-2 offsets are relative to assertion of the packet interrupt.
        # This four-wire I2C connection polls, so approximate that instant with
        # ROS host receipt time. Relative offsets within the batch are preserved.
        received_ns = self.now_ns()
        reference_delta = 0
        reports = []
        _separate_batch(packet, reports)
        for report, data in reports:
            if report == 0xFB:  # base timestamp reference, units of 100 us
                reference_delta = -int.from_bytes(data[1:5], "little", signed=True)
            elif report == 0xFA:  # timestamp rebase
                reference_delta += int.from_bytes(data[1:5], "little", signed=True)
            else:
                self._process_report(report, data)
                if report not in self.recent or data[1] in self.recent[report]:
                    continue
                self.recent[report].append(data[1])
                delay = ((data[2] & 0xFC) << 6) + data[3]
                stamp_ns = received_ns + (reference_delta + delay) * 100_000
                self.on_sample(report, stamp_ns, data[2] & 3, self._readings[report])


def header(stamp_ns):
    seconds, nanos = divmod(stamp_ns, 1_000_000_000)
    return Header(frame_id="imu_link", stamp=Time(sec=seconds, nanosec=nanos))


def vector(values):
    return Vector3(x=values[0], y=values[1], z=values[2])


class MotionStreams:
    def __init__(self, node):
        self.node = node
        self.imu = node.create_publisher(Imu, "/imu/data", qos_profile_sensor_data)
        self.linear = node.create_publisher(Vector3Stamped, "/imu/linear_accel_mps2", qos_profile_sensor_data)
        self.mag = node.create_publisher(MagneticField, "/imu/magnetic_field", qos_profile_sensor_data)
        self.diag = node.create_publisher(DiagnosticArray, "/diagnostics", 10)
        self.pending = {}
        self.accuracy = {}
        self.last_rx = {}

    def received(self, report, stamp_ns, accuracy, values):
        self.last_rx[report] = time.monotonic()
        self.accuracy[report] = accuracy
        if report == MAG:
            # SH-2 calibrated magnetic field is in microtesla; ROS uses tesla.
            self.mag.publish(MagneticField(header=header(stamp_ns),
                                           magnetic_field=vector([v * 1e-6 for v in values])))
        elif report == LINEAR:
            self.linear.publish(Vector3Stamped(header=header(stamp_ns), vector=vector(values)))
        else:
            self.pending[report] = (stamp_ns, values)
            if all(r in self.pending for r in IMU_REPORTS):
                self.publish_imu()

    def publish_imu(self):
        stamps = [self.pending[r][0] for r in IMU_REPORTS]
        newest = max(stamps)
        # Each combined message uses fresh reports from a single sampling window.
        if newest - min(stamps) > INTERVAL_US * 1000:
            oldest = min(IMU_REPORTS, key=lambda r: self.pending[r][0])
            del self.pending[oldest]
            return
        msg = Imu(header=header(newest),
                  linear_acceleration=vector(self.pending[ACCEL][1]),
                  angular_velocity=vector(self.pending[GYRO][1]))
        q = self.pending[ROTATION][1]
        norm = math.hypot(*q)
        if norm:
            x, y, z, w = (v / norm for v in q)
            msg.orientation = Quaternion(x=x, y=y, z=z, w=w)
        if not norm or self.accuracy[ROTATION] == 0:
            msg.orientation_covariance[0] = -1.0
        self.imu.publish(msg)
        self.pending.clear()

    def health(self, error=None):
        missing = [REPORTS[r] for r in REPORTS
                   if time.monotonic() - self.last_rx.get(r, -math.inf) > 1.0]
        if error or missing:
            level = DiagnosticStatus.STALE
            summary = error or "Missing fresh reports: " + ", ".join(missing)
        elif min(self.accuracy.values()) < 2:
            level = DiagnosticStatus.WARN
            summary = "Streaming; calibration accuracy low or unreliable"
        else:
            level = DiagnosticStatus.OK
            summary = "Streaming"
        values = [KeyValue(key=f"{REPORTS[r]}_accuracy", value=ACCURACY[code])
                  for r, code in self.accuracy.items()]
        values.append(KeyValue(key="timestamp_reference", value="host receipt with SH-2 report offsets"))
        status = DiagnosticStatus(name="BNO085 IMU", hardware_id="i2c-1/0x4a", level=level,
                                  message=summary, values=values)
        self.diag.publish(DiagnosticArray(header=header(self.node.get_clock().now().nanoseconds),
                                          status=[status]))

    def run(self):
        bus = ExtendedI2C(BUS)
        try:
            self.pending.clear()
            self.last_rx.clear()
            self.accuracy.clear()
            sensor = ReportReader(bus, lambda: self.node.get_clock().now().nanoseconds, self.received)
            self.node.get_logger().info("Receiving BNO085 reports on i2c-1 at 0x4a")
            last_status = started = time.monotonic()
            while rclpy.ok():
                sensor._process_available_packets(max_packets=5)
                now = time.monotonic()
                if now - last_status >= 1.0:
                    if any(now - self.last_rx.get(r, started) > 3.0 for r in REPORTS):
                        raise RuntimeError("BNO085 report stream stalled")
                    self.health()
                    last_status = now
                rclpy.spin_once(self.node, timeout_sec=0.002)
        finally:
            bus.deinit()


def main():
    rclpy.init()
    node = rclpy.create_node("skala_bno085")
    motion = MotionStreams(node)
    try:
        while rclpy.ok():
            try:
                motion.run()
            except (OSError, KeyError, IndexError, ValueError, RuntimeError) as error:
                if rclpy.ok():
                    node.get_logger().warning(f"BNO085: {error}; retrying in two seconds")
                    motion.health(str(error))
                    time.sleep(2)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
