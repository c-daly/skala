"""Publish Pi health and read-only OpenCR bench telemetry to ROS."""

import argparse
import json
import math
import os
import re
import shutil
import time
from pathlib import Path

import rclpy
import serial
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Vector3Stamped
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Temperature
from std_msgs.msg import Float32

from opencr_usb import OpenCR, STATUS_LINE, STATUS_TIMEOUT


IMU_LINE = re.compile(rb"imu detected=1 acc_raw=(-?\d+),(-?\d+),(-?\d+) gyro_raw=(-?\d+),(-?\d+),(-?\d+)")
THERMAL = Path("/sys/class/thermal")
IMU_CALIBRATION = Path.home() / ".config/skala/imu-calibration.json"
IMU_REQUEST_INTERVAL = 0.05


def load_imu_calibration():
    try:
        data = json.loads(IMU_CALIBRATION.read_text())
    except FileNotFoundError:
        return None
    keys = ("accel_bias_counts", "accel_mps2_per_count", "gyro_bias_counts")
    vectors = tuple(tuple(float(value) for value in data[key]) for key in keys)
    if any(len(vector) != 3 or not all(map(math.isfinite, vector)) for vector in vectors):
        raise ValueError("IMU calibration must contain three finite values per vector")
    if min(vectors[1]) <= 0:
        raise ValueError("IMU accelerometer scales must be positive")
    return vectors


def diagnostic(name, hardware, level, message, values):
    return DiagnosticStatus(
        name=name, hardware_id=hardware, level=level, message=message,
        values=[KeyValue(key=key, value=str(value)) for key, value in values.items()],
    )


class RobotTelemetry(Node):
    def __init__(self, port):
        super().__init__("skala_telemetry")
        self.port = port
        self.board = None
        self.status = None
        self.last_status = float("-inf")
        self.last_imu = float("-inf")
        self.imu_state = "waiting"
        self.next_connect = 0.0
        self.next_imu = 0.0
        self.serial_error = "Waiting for serial port"
        self.diagnostics = self.create_publisher(DiagnosticArray, "/diagnostics", 10)
        self.accel = self.create_publisher(Vector3Stamped, "/opencr/imu/accel_raw", qos_profile_sensor_data)
        self.gyro = self.create_publisher(Vector3Stamped, "/opencr/imu/gyro_raw", qos_profile_sensor_data)
        try:
            self.imu_calibration = load_imu_calibration()
        except (OSError, ValueError, TypeError, KeyError) as error:
            self.get_logger().warning(f"Could not load IMU calibration: {error}")
            self.imu_calibration = None
        if self.imu_calibration is not None:
            self.accel_mps2 = self.create_publisher(
                Vector3Stamped, "/opencr/imu/accel_mps2", qos_profile_sensor_data,
            )
            self.gyro_corrected = self.create_publisher(
                Vector3Stamped, "/opencr/imu/gyro_bias_corrected_counts", qos_profile_sensor_data,
            )
        self.temperature = self.create_publisher(Temperature, "/pi/cpu_temperature", qos_profile_sensor_data)
        self.wifi = self.create_publisher(Float32, "/pi/wifi_signal_dbm", qos_profile_sensor_data)
        self.create_timer(0.01, self.poll_serial)
        self.create_timer(1.0, self.publish_health)

    def close_board(self):
        if self.board is not None:
            self.board.connection.close()
            self.board = None
        self.status = None
        self.last_imu = float("-inf")
        self.imu_state = "waiting"

    def poll_serial(self):
        now = time.monotonic()
        try:
            if self.board is None:
                if now < self.next_connect:
                    return
                self.next_connect = now + 2.0
                self.board = OpenCR(serial.Serial(
                    self.port, 115200, timeout=0, write_timeout=0.1, exclusive=True,
                ))
                self.serial_error = "Waiting for OpenCR status"

            line = self.board.read_line(timeout=0)
            if line is not None:
                self.handle_line(line, now)
            if (self.status is not None and not self.status.armed
                    and now - self.last_status < STATUS_TIMEOUT and now >= self.next_imu):
                self.board.send(b"IMU\n")
                self.next_imu = now + IMU_REQUEST_INTERVAL
        except (OSError, RuntimeError) as error:
            self.serial_error = str(error)
            self.close_board()
            self.next_connect = now + 2.0

    def handle_line(self, line, now):
        status = self.board.parse_status(line)
        if status is not None:
            self.status = status
            self.last_status = now
            return
        if line == b"imu detected=0":
            self.imu_state = "not detected"
            self.last_imu = float("-inf")
            return
        match = IMU_LINE.fullmatch(line)
        if match is None:
            return
        stamp = self.get_clock().now().to_msg()
        counts = tuple(map(float, match.groups()))
        readings = [(self.accel, counts[:3]), (self.gyro, counts[3:])]
        if self.imu_calibration is not None:
            accel_bias, accel_scale, gyro_bias = self.imu_calibration
            readings.extend((
                (self.accel_mps2, [(value - bias) * scale
                                  for value, bias, scale in zip(counts[:3], accel_bias, accel_scale)]),
                (self.gyro_corrected, [value - bias for value, bias in zip(counts[3:], gyro_bias)]),
            ))
        for publisher, axes in readings:
            message = Vector3Stamped()
            message.header.stamp = stamp
            message.header.frame_id = "opencr_imu"
            message.vector.x, message.vector.y, message.vector.z = axes
            publisher.publish(message)
        self.last_imu = now
        self.imu_state = "raw counts"

    def opencr_health(self):
        now = time.monotonic()
        if self.status is None or now - self.last_status >= STATUS_TIMEOUT:
            reason = self.serial_error if self.status is None else "No recent status"
            return diagnostic("OpenCR status", self.port, DiagnosticStatus.STALE, reason, {})
        match = STATUS_LINE.fullmatch(self.status.line.encode("ascii"))
        mode, sw1, sw2, d8, d7, latch = (field.decode("ascii") for field in match.groups())
        imu_state = self.imu_state
        if self.status.armed:
            imu_state = "paused while armed"
        elif imu_state == "raw counts" and now - self.last_imu >= STATUS_TIMEOUT:
            imu_state = "stale"
        return diagnostic(
            "OpenCR status", self.port, DiagnosticStatus.WARN if self.status.latched else DiagnosticStatus.OK,
            f"{mode}, stop {latch}", dict(sw1=sw1, sw2=sw2, d8=d8, d7=d7, imu=imu_state),
        )

    def pi_health(self, stamp):
        try:
            memory = {}
            for line in Path("/proc/meminfo").read_text().splitlines():
                key, _, value = line.partition(":")
                if key in {"MemTotal", "MemAvailable"}:
                    memory[key] = int(value.split()[0])
            disk = shutil.disk_usage("/")
            load = os.getloadavg()
            values = {
                "load_1m": load[0], "load_5m": load[1], "load_15m": load[2],
                "memory_total_kib": memory["MemTotal"],
                "memory_available_kib": memory["MemAvailable"],
                "root_free_bytes": disk.free, "root_total_bytes": disk.total,
                "uptime_seconds": Path("/proc/uptime").read_text().split()[0],
            }
        except (OSError, ValueError, KeyError, IndexError) as error:
            return diagnostic("Pi health", "raspberry-pi", DiagnosticStatus.WARN, str(error), {})

        for zone in THERMAL.glob("thermal_zone*"):
            try:
                if zone.joinpath("type").read_text().strip() != "cpu-thermal":
                    continue
                value = int(zone.joinpath("temp").read_text()) / 1000
            except (OSError, ValueError):
                continue
            temperature = Temperature(temperature=value)
            temperature.header.stamp = stamp
            self.temperature.publish(temperature)
            values["cpu_temperature_c"] = value
            break
        try:
            wireless = Path("/proc/net/wireless").read_text().splitlines()[2:]
            for interface in wireless:
                name, _, fields = interface.partition(":")
                if name.strip() != "wlan0":
                    continue
                signal = float(fields.split()[2])
                if -120 <= signal < 0:
                    self.wifi.publish(Float32(data=signal))
                    values["wifi_signal_dbm"] = signal
                break
        except (OSError, ValueError, IndexError):
            pass
        return diagnostic("Pi health", "raspberry-pi", DiagnosticStatus.OK, "Reporting", values)

    def publish_health(self):
        report = DiagnosticArray()
        report.header.stamp = self.get_clock().now().to_msg()
        report.status = [self.pi_health(report.header.stamp), self.opencr_health()]
        self.diagnostics.publish(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    args = parser.parse_args()
    rclpy.init(args=[])
    node = RobotTelemetry(args.port)
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.close_board()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
