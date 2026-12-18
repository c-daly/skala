"""Drive the OpenRB tracks from the Pi's paired DualShock and publish measured feedback."""

import argparse
import math
import time
from contextlib import ExitStack

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus
from rclpy.clock import Clock, ClockType
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import JointState, Temperature
from std_msgs.msg import Float32

from dualshock_input import DualShockInput, SteeringCalibration, STICK_DEADZONE
from local_gamepad import LocalGamepad
from openrb_drive import OpenRBDrive
from robot_telemetry import diagnostic, pi_health


MOTOR_NAMES = {1: "right_track_motor", 2: "left_track_motor"}
RADIANS_PER_COUNT = math.tau / 4096
RADIANS_PER_SECOND_PER_UNIT = math.tau * 0.229 / 60
# The bench pad returned up to 38% right at rest and briefly reached 41%
# as the operator pushed straight forward. Keep its full steering endpoints.
BENCH_STEERING = SteeringCalibration(address="06:12:9c:84:0f:5f",
                                     right_neutral=0.44, left_neutral=STICK_DEADZONE)


class OpenRBGamepadNode(Node):
    def __init__(self, port, directions="stick"):
        super().__init__("skala_openrb_gamepad")
        self.port = port
        self.directions = directions
        self.drive = OpenRBDrive(port, self.get_logger().info)
        self.gamepad = LocalGamepad(DualShockInput(directions=directions,
                                                   steering_calibration=BENCH_STEERING), self.drive,
                                    self.get_logger().info)
        self.joints = self.create_publisher(JointState, "/skala/drive/joint_states",
                                            qos_profile_sensor_data)
        self.temperature = self.create_publisher(Temperature, "/pi/cpu_temperature", qos_profile_sensor_data)
        self.wifi = self.create_publisher(Float32, "/pi/wifi_signal_dbm", qos_profile_sensor_data)
        self.diagnostics = self.create_publisher(DiagnosticArray, "/diagnostics", 10)
        self.published_sample = {}
        steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(0.01, self.poll, clock=steady)
        self.create_timer(0.1, self.publish_joints, clock=steady)
        self.create_timer(0.5, self.publish_health, clock=steady)

    def poll(self):
        # Read the physical deadman before any scheduled motor traffic.
        self.gamepad.tick(None, None, time.monotonic())
        self.drive.tick(None, time.monotonic())

    def publish_joints(self):
        if not self.drive.connected:
            self.published_sample.clear()
            return
        now = time.monotonic()
        ros_now = self.get_clock().now()
        for motor, sample in self.drive.last_feedback.items():
            stamp = sample["stamp"]
            if stamp == self.published_sample.get(motor):
                continue
            # A separate message preserves each addressed motor's acquisition time.
            msg = JointState()
            msg.header.stamp = (ros_now - Duration(seconds=max(0.0, now - stamp))).to_msg()
            msg.name = [MOTOR_NAMES[motor]]
            msg.position = [sample["position"] * RADIANS_PER_COUNT]
            msg.velocity = [sample["velocity"] * RADIANS_PER_SECOND_PER_UNIT]
            self.joints.publish(msg)
            self.published_sample[motor] = stamp

    def publish_health(self):
        report = DiagnosticArray()
        report.header.stamp = self.get_clock().now().to_msg()
        available = self.drive.connected and self.gamepad.opened
        report.status = [diagnostic(
            "Track drive", self.port, DiagnosticStatus.OK if available else DiagnosticStatus.WARN,
            self.drive.reason, {"phase": self.drive.phase, "control_source": "gamepad",
                                "directions": self.directions,
                                "openrb_connected": self.drive.connected,
                                "gamepad_open": self.gamepad.opened,
                                "centered_and_released": self.gamepad.can_press,
                                "gamepad_error": self.gamepad.last_error or ""},
        )]
        now = time.monotonic()
        for motor, name in MOTOR_NAMES.items():
            sample = self.drive.last_feedback.get(motor)
            if not self.drive.connected or sample is None or now - sample["stamp"] > 2.0:
                report.status.append(diagnostic(name, f"XL430 ID {motor}", DiagnosticStatus.STALE,
                                                "Waiting for motor feedback", {}))
                continue
            values = {key: sample[key] for key in ("position", "velocity", "goal", "torque", "load",
                                                   "pwm", "decivolts", "temp_c", "watchdog", "error")}
            values["sample_age_s"] = round(now - sample["stamp"], 3)
            level = DiagnosticStatus.ERROR if sample["error"] else DiagnosticStatus.OK
            message = "Motor hardware error" if sample["error"] else "Motor feedback"
            report.status.append(diagnostic(name, f"XL430 ID {motor}", level, message, values))
        report.status.append(pi_health(report.header.stamp, self.temperature, self.wifi))
        self.diagnostics.publish(report)

    def close(self):
        try:
            self.gamepad.close()
        finally:
            self.drive.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="OpenRB USB serial device")
    parser.add_argument("--directions", choices=("stick", "dpad"), default="stick",
                        help="directional control on the DualShock (default: left stick)")
    args = parser.parse_args()
    with ExitStack() as cleanup:
        rclpy.init(args=[])
        cleanup.callback(rclpy.try_shutdown)
        node = OpenRBGamepadNode(args.port, args.directions)
        cleanup.callback(node.destroy_node)
        cleanup.callback(node.close)
        try:
            rclpy.spin(node)
        except (KeyboardInterrupt, ExternalShutdownException):
            pass


if __name__ == "__main__":
    main()
