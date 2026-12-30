"""Setpoints for one guarded gym owner. All access is under the gym condition."""

from __future__ import annotations

import math
from typing import Any

from skala_sim.gym_protocol import RequestError, number

TRACKS = ("left_track", "right_track")
HEAD = ("camera_pan", "camera_tilt")
# Only a new drive instruction renews motion. Observe and pan/tilt are independent.
DRIVE_LEASE_S = 4.0
FEEDBACK_AGE_S = 0.5


def velocity(left: float, right: float, spacing: float) -> tuple[float, float]:
    return (left + right) / 2, (right - left) / spacing


class DirectControl:
    """Hold a signed track pair and camera positions between decisions."""

    def __init__(self, geometry: dict[str, Any], spacing: float, linear: float, angular: float) -> None:
        self.spacing = spacing
        self.linear = linear
        self.angular = angular
        limit = linear + spacing * angular / 2
        self.limits = {
            **{name: (-limit, limit) for name in TRACKS},
            **{f"camera_{axis}": tuple(geometry[axis + "_limits_rad"]) for axis in ("pan", "tilt")},
        }
        self.active = False
        self.targets: dict[str, float] = {}
        self.deadline: float | None = None
        self.motion: tuple[float, float] | None = None
        self.position: tuple[float, float] | None = None
        self.odom_time = self.joint_time = -math.inf
        self.odom_wall = self.joint_wall = -math.inf

    def actuators(self) -> list[dict[str, Any]]:
        axes = []
        for name, (low, high) in self.limits.items():
            drive = name in TRACKS
            item = {
                "name": name,
                "dtype": "float32",
                "shape": [1],
                "frame": "body",
                "units": "m/s" if drive else "rad",
                "low": [low],
                "high": [high],
                "control": "setpoint",
                "feedback": "body_velocity" if drive else "camera_position",
            }
            if drive:
                item["constraints"] = {
                    "mean_speed_max": self.linear,
                    "track_difference_max": self.angular * self.spacing,
                    "lease_seconds": DRIVE_LEASE_S,
                }
            axes.append(item)
        return axes

    def sensors(self, rate: float) -> list[dict[str, Any]]:
        return [
            {
                "name": name,
                "dtype": "float32",
                "shape": [2],
                "units": units,
                "frame": "body",
                "rate_hz": rate,
                "labels": labels,
            }
            for name, units, labels in (
                ("body_velocity", "m/s,rad/s", ["forward", "yaw"]),
                ("camera_position", "rad", ["pan", "tilt"]),
                ("track_target", "m/s", ["left", "right"]),
                ("camera_target", "rad", ["pan", "tilt"]),
            )
        ]

    def ready(self, stamp: float, now: float) -> bool:
        # Joint states can be slightly ahead of the most recent odometry tick.
        return (
            self.motion is not None
            and self.position is not None
            and all(math.isfinite(n) for n in (*self.motion, *self.position))
            and now - min(self.odom_wall, self.joint_wall) <= FEEDBACK_AGE_S
            and abs(stamp - self.odom_time) <= FEEDBACK_AGE_S
            and abs(stamp - self.joint_time) <= FEEDBACK_AGE_S
        )

    def start(self) -> None:
        if self.position is None:
            raise RequestError(503, "Waiting for camera joints")
        self.targets = dict.fromkeys(TRACKS, 0.0)
        for name, value in zip(HEAD, self.position):
            lo, hi = self.limits[name]
            self.targets[name] = min(hi, max(lo, value))
        self.deadline = None
        self.active = True

    def clear(self) -> None:
        self.active = False
        self.targets.clear()
        self.deadline = None

    def expired(self, now: float) -> bool:
        return self.deadline is not None and now >= self.deadline

    def update(self, command: dict[str, Any], now: float) -> None:
        """Validate a complete prospective pair before changing any axis or timer."""
        if not self.active or self.expired(now):
            raise RequestError(409, "Direct control ended")
        if not isinstance(command, dict) or not command or command.keys() - self.limits.keys():
            raise RequestError(400, "Expected one or more direct actuators")
        target = self.targets.copy()
        for name, value in command.items():
            if not isinstance(value, list) or len(value) != 1:
                raise RequestError(400, f"Expected one value for {name}")
            target[name] = number({name: value[0]}, name)
            low, high = self.limits[name]
            if not low <= target[name] <= high:
                raise RequestError(400, f"{name} outside its limits")
        if command.keys() & TRACKS:
            linear, angular = velocity(target["left_track"], target["right_track"], self.spacing)
            if abs(linear) > self.linear or abs(angular) > self.angular:
                raise RequestError(400, "Track pair exceeds speed or turn limits")
            self.deadline = now + DRIVE_LEASE_S if linear or angular else None
        self.targets = target

    @property
    def twist(self) -> tuple[float, float]:
        return velocity(self.targets[TRACKS[0]], self.targets[TRACKS[1]], self.spacing)

    def observation(self) -> dict[str, list[float]]:
        if self.motion is None or self.position is None or not self.active:
            raise RequestError(503, "Actuator feedback unavailable")
        return {
            "body_velocity": list(self.motion),
            "camera_position": list(self.position),
            "track_target": [self.targets[k] for k in TRACKS],
            "camera_target": [self.targets[k] for k in HEAD],
        }
