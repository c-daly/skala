"""Publish Pi and OpenCR telemetry, with optional remote track control."""

import argparse
import json
import math
import os
import re
import shutil
import time
from contextlib import suppress
from pathlib import Path

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Twist, Vector3Stamped
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, Temperature
from std_msgs.msg import Bool, Float32, String

from opencr_usb import STATUS_LINE, STATUS_TIMEOUT, control_connection
from remote_drive import COMMAND_TIMEOUT, FEEDBACK_ID, RemoteDrive


IMU_LINE = re.compile(rb"imu detected=1 acc_raw=(-?\d+),(-?\d+),(-?\d+) gyro_raw=(-?\d+),(-?\d+),(-?\d+)")
THERMAL = Path("/sys/class/thermal")
IMU_CALIBRATION = Path.home() / ".config/skala/imu-calibration.json"
IMU_REQUEST_INTERVAL = 0.05
GRAVITY = 9.80665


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
    gyro_scale = data.get("gyro_rad_s_per_count")
    if gyro_scale is not None:
        gyro_scale = tuple(map(float, gyro_scale))
        if len(gyro_scale) != 3 or not all(math.isfinite(value) and value > 0 for value in gyro_scale):
            raise ValueError("IMU gyroscope scales must contain three finite positive values")
    return (*vectors, gyro_scale)


def diagnostic(name, hardware, level, message, values):
    return DiagnosticStatus(
        name=name, hardware_id=hardware, level=level, message=message,
        values=[KeyValue(key=key, value=str(value)) for key, value in values.items()],
    )


def pi_health(stamp, temperature_publisher, wifi_publisher):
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
        temperature_publisher.publish(temperature)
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
                wifi_publisher.publish(Float32(data=signal))
                values["wifi_signal_dbm"] = signal
            break
    except (OSError, ValueError, IndexError):
        pass
    return diagnostic("Pi health", "raspberry-pi", DiagnosticStatus.OK, "Reporting", values)


class GravityEstimate:
    """Track the upward specific-force vector in the IMU frame."""

    def __init__(self):
        self.up = None
        self.previous_time = None

    def remove(self, acceleration, angular_velocity, now):
        magnitude = math.hypot(*acceleration)
        near_gravity = abs(magnitude - GRAVITY) < 0.10 * GRAVITY
        dt = 0.0 if self.previous_time is None else now - self.previous_time
        self.previous_time = now
        if self.up is None or not 0 < dt <= 0.25:
            self.up = [value / magnitude for value in acceleration] if near_gravity else None
        else:
            x, y, z = self.up
            wx, wy, wz = angular_velocity
            predicted = (x + dt * (wz*y - wy*z),
                         y + dt * (wx*z - wz*x),
                         z + dt * (wy*x - wx*y))
            if near_gravity:
                weight = 1 - math.exp(-dt / 1.5)
                predicted = tuple((1 - weight) * value + weight * measured / magnitude
                                  for value, measured in zip(predicted, acceleration))
            length = math.hypot(*predicted)
            self.up = [value / length for value in predicted]
        if self.up is None:
            return None
        return [measured - GRAVITY * up for measured, up in zip(acceleration, self.up)]


class RobotTelemetry(Node):
    def __init__(self, port, motors=None, gamepad=None):
        super().__init__("skala_telemetry")
        self.port = port
        self.board = None
        self.uart_context = None
        self.status = None
        self.last_status = float("-inf")
        self.last_imu = float("-inf")
        self.imu_state = "waiting"
        self.next_connect = 0.0
        self.next_imu = 0.0
        self.serial_error = "Waiting for serial port"
        self.drive = None
        self.gamepad = None
        if motors:
            self.drive = RemoteDrive(motors, self.send_drive, self.get_logger().info)
            self.feedback = self.create_publisher(String, "/opencr/drive/feedback", 10)
            if gamepad is None:
                self.create_subscription(Bool, "/skala/drive/arm", self.drive_arm, 1)
                self.create_subscription(Twist, "/skala/cmd_vel", self.drive_command, 1)
            else:
                from local_gamepad import LocalGamepad
                self.gamepad = LocalGamepad(gamepad, self.drive, self.get_logger().info)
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
            if self.imu_calibration[3] is not None:
                self.imu = self.create_publisher(Imu, "/opencr/imu/data_raw", qos_profile_sensor_data)
                self.linear_accel = self.create_publisher(
                    Vector3Stamped, "/opencr/imu/linear_accel_mps2", qos_profile_sensor_data,
                )
                self.gravity = GravityEstimate()
        self.temperature = self.create_publisher(Temperature, "/pi/cpu_temperature", qos_profile_sensor_data)
        self.wifi = self.create_publisher(Float32, "/pi/wifi_signal_dbm", qos_profile_sensor_data)
        self.create_timer(0.01, self.poll_serial)
        self.create_timer(1.0, self.publish_health)

    def send_drive(self, frame):
        if self.board is None:
            return
        try:
            self.board.send(frame)
        except OSError as error:
            self.serial_error = str(error)
            self.close_board()
            self.next_connect = time.monotonic() + 2

    def drive_arm(self, message, info):
        if not message.data:
            self.drive.disarm("operator disarmed")
        elif 0 <= time.time_ns() - info["source_timestamp"] < COMMAND_TIMEOUT * 1e9:
            self.drive.arm(self.status, self.last_status, time.monotonic())

    def drive_command(self, message, info):
        # The ROS publisher is the local Foxglove bridge. Ignore old DDS samples.
        age = (time.time_ns() - info["source_timestamp"]) / 1e9
        if not 0 <= age < COMMAND_TIMEOUT:
            return
        now = time.monotonic()
        self.drive.command(message.linear.x, message.angular.z,
                           (message.linear.y, message.linear.z, message.angular.x, message.angular.y),
                           now - age, now)

    def close_board(self):
        board, self.board = self.board, None
        if self.drive and self.drive.phase != "disarmed":
            if board is not None:
                with suppress(OSError):
                    board.send(b"DISARM\n")
            self.drive.disarm("serial connection closed")
        if self.gamepad:
            self.gamepad.close()
        if self.uart_context is not None:
            self.uart_context.__exit__(None, None, None)
            self.uart_context = None
        self.status = None
        self.last_status = float("-inf")
        self.last_imu = float("-inf")
        self.imu_state = "waiting"

    def poll_serial(self):
        now = time.monotonic()
        try:
            if self.board is None:
                if now < self.next_connect:
                    return
                self.next_connect = now + 2.0
                uart = control_connection(self.port, "telemetry")
                self.board = uart.__enter__()
                self.uart_context = uart
                self.serial_error = "Waiting for OpenCR status"

            for _ in range(16):
                if self.board is None:
                    return
                line = self.board.read_line(timeout=0)
                if line is None:
                    break
                self.handle_line(line, now)
            if self.gamepad:
                self.gamepad.tick(self.status, self.last_status, now)
            if self.drive:
                self.drive.tick(self.last_status, now)
            if (self.board is not None and self.status is not None
                    and (not self.status.armed or (self.drive and self.imu_state == "raw counts"))
                    and now - self.last_status < STATUS_TIMEOUT and now >= self.next_imu):
                self.board.send(b"IMU\n")
                self.next_imu = now + IMU_REQUEST_INTERVAL
        except (OSError, RuntimeError) as error:
            self.serial_error = str(error)
            self.close_board()
            self.next_connect = now + 2.0

    def handle_line(self, line, now):
        status = self.board.parse_status(line)
        if self.drive:
            self.drive.handle(line, status, now)
            if FEEDBACK_ID.fullmatch(line):
                self.feedback.publish(String(data=line.decode("ascii")))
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
            accel_bias, accel_scale, gyro_bias, gyro_scale = self.imu_calibration
            acceleration = [(value - bias) * scale
                            for value, bias, scale in zip(counts[:3], accel_bias, accel_scale)]
            angular_counts = [value - bias for value, bias in zip(counts[3:], gyro_bias)]
            readings.extend((
                (self.accel_mps2, acceleration),
                (self.gyro_corrected, angular_counts),
            ))
            if gyro_scale is not None:
                angular_velocity = [value * scale for value, scale in zip(angular_counts, gyro_scale)]
                imu = Imu()
                imu.header.stamp = stamp
                imu.header.frame_id = "opencr_imu"
                imu.orientation_covariance[0] = -1.0
                imu.linear_acceleration.x, imu.linear_acceleration.y, imu.linear_acceleration.z = acceleration
                imu.angular_velocity.x, imu.angular_velocity.y, imu.angular_velocity.z = angular_velocity
                self.imu.publish(imu)
                linear = self.gravity.remove(acceleration, angular_velocity, now)
                if linear is not None:
                    readings.append((self.linear_accel, linear))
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
            return diagnostic("OpenCR status", self.port, DiagnosticStatus.STALE, reason,
                              {"boot_mode": "unknown"})
        match = STATUS_LINE.fullmatch(self.status.line.encode("ascii"))
        mode, sw1, sw2, d8, d7, latch = (field.decode("ascii") for field in match.groups())
        imu_state = self.imu_state
        if self.status.armed and not (self.drive and imu_state == "raw counts"):
            imu_state = "paused while armed"
        elif imu_state == "raw counts" and now - self.last_imu >= STATUS_TIMEOUT:
            imu_state = "stale"
        return diagnostic(
            "OpenCR status", self.port, DiagnosticStatus.WARN if self.status.latched else DiagnosticStatus.OK,
            f"{mode}, stop {latch}", dict(boot_mode="application", sw1=sw1, sw2=sw2,
                                          d8=d8, d7=d7, imu=imu_state),
        )

    def pi_health(self, stamp):
        return pi_health(stamp, self.temperature, self.wifi)

    def publish_health(self):
        report = DiagnosticArray()
        report.header.stamp = self.get_clock().now().to_msg()
        report.status = [self.pi_health(report.header.stamp), self.opencr_health()]
        if self.drive:
            report.status.append(diagnostic("Track drive", self.port, DiagnosticStatus.OK,
                                            self.drive.phase, {"detail": self.drive.reason}))
        self.diagnostics.publish(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--drive", type=int, nargs=2, metavar=("LEFT", "RIGHT"),
                       help="enable ROS control with signed motor IDs verified for forward travel")
    modes.add_argument("--gamepad", action="store_true",
                       help="drive the commissioned tracks with the Pi's Bluetooth DualShock 4")
    args = parser.parse_args()
    if args.drive and sorted(map(abs, args.drive)) != [1, 2]:
        parser.error("--drive needs IDs 1 and 2, each once, signed for forward travel")
    rclpy.init(args=[])
    gamepad = None
    motors = args.drive
    if args.gamepad:
        from dualshock_input import DualShockInput
        gamepad = DualShockInput()
        motors = (2, -1)  # Chassis-forward direction verified on both raised tracks.
    node = RobotTelemetry(args.port, motors, gamepad)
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
