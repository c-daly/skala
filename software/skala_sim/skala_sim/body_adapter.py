"""Adapt Skala's guarded simulator to the common Skala body endpoint."""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Callable
from pathlib import Path
import time
from typing import Any, TYPE_CHECKING
from uuid import uuid4

from skala_body.session import EXCHANGE, BodyUnavailable
from skala_sim.gym_protocol import RequestError, number

if TYPE_CHECKING:
    from skala_sim.gym_bridge import WaypointGym

LOG = logging.getLogger(__name__)
SCAN_SIZE = 36


class SimulatorBody:
    """One lease on the existing gym, with body-relative sensor feedback."""

    def __init__(self, gym: WaypointGym, share: Path) -> None:
        self.gym = gym
        parameters = json.loads((share / "config/parameters.json").read_text())
        if not all(
            math.isfinite(value) and value > 0
            for value in (gym.max_linear, gym.max_angular, gym.spacing)
        ):
            raise ValueError("invalid body limits")
        limit = gym.max_linear + gym.spacing * gym.max_angular / 2
        self.manifest: dict[str, Any] = {
            "type": "manifest",
            "exchange": EXCHANGE,
            "entity_id": uuid4().hex,
            "kind": "body",
            "world_frame": "body",
            "clock": "realtime",
            "sensors": [
                {
                    "name": "range_scan",
                    "dtype": "float32",
                    "shape": [SCAN_SIZE],
                    "units": "m",
                    "frame": "body",
                    "rate_hz": parameters["lidar_rate_hz"],
                    "low": [parameters["lidar_min_range_m"]] * SCAN_SIZE,
                    "high": [parameters["lidar_max_range_m"]] * SCAN_SIZE,
                    "angles_rad": [i * math.tau / SCAN_SIZE for i in range(SCAN_SIZE)],
                }
            ],
            "actuators": [
                {
                    "name": "track_pulse",
                    "dtype": "float32",
                    "shape": [3],
                    "units": "m/s,m/s,s",
                    "frame": "body",
                    "low": [-limit, -limit, 0.05],
                    "high": [limit, limit, 2.0],
                    "description": "Left and right track velocities and bounded duration",
                    "constraints": {
                        "mean_speed_max": gym.max_linear,
                        "track_difference_max": gym.spacing * gym.max_angular,
                    },
                }
            ],
        }
        self.token: str | None = None
        self.sequence = 0
        self.last_capture = -math.inf

    def connect(self, *, disconnected: Callable[[], bool] | None = None) -> None:
        try:
            self.token = self.gym.start({}, disconnected=disconnected)["session"]
        except RequestError as exc:
            status = "busy" if exc.code == 409 else "unavailable"
            raise BodyUnavailable(status, "body control was not granted") from exc
        self.observe()

    def _require_current(self) -> None:
        try:
            self.gym.require_owner(self.token)
        except RequestError as exc:
            raise BodyUnavailable("unavailable", "body control ended") from exc
        if self.gym.sequence != self.sequence:
            raise BodyUnavailable("uncertain", "body command sequence changed")

    def _observation(self, minimum_capture: float) -> dict[str, Any] | None:
        self._require_current()
        if not self.gym.state()["ready"]:
            return None
        # The scan is available independently of the browser's choice of pose
        # source or its display of the simulator scenario.
        capture, _, scan = self.gym.scan_odometry.observation or (None, None, None)
        now = self.gym.sim_time
        if (
            capture is None
            or scan is None
            or not math.isfinite(capture)
            or not math.isfinite(now)
            or not 0 <= now - capture <= 0.5
            or capture <= self.last_capture
            or capture < minimum_capture
        ):
            return None
        if (
            len(scan) != SCAN_SIZE
            or sum(value is not None for value in scan) < 6
            or any(
                value is not None
                and (type(value) not in (float, int) or not math.isfinite(value))
                for value in scan
            )
        ):
            raise BodyUnavailable("unavailable", "invalid range observation")
        self.gym.renew(self.token)
        self.last_capture = capture
        return {
            "observation": {"range_scan": list(scan)},
            "capture_time": capture,
            "body_time": now,
        }

    def observe(self, minimum_capture: float = -math.inf) -> dict[str, Any]:
        deadline = time.monotonic() + 3.0
        # Ownership, epoch and sensor data are checked under the same lock.
        with self.gym.changed:
            while True:
                observation = self._observation(minimum_capture)
                if observation is not None:
                    return observation
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise BodyUnavailable("uncertain", "no fresh body observation")
                self.gym.changed.wait(timeout=min(remaining, 0.05))

    def execute(self, command: dict[str, Any]) -> dict[str, Any]:
        with self.gym.changed:
            self._require_current()
        pulse = command.get("track_pulse")
        if set(command) != {"track_pulse"} or not isinstance(pulse, list) or len(pulse) != 3:
            raise BodyUnavailable("rejected", "expected one track pulse")
        data = dict(zip(("left", "right", "duration"), pulse))
        try:
            left, right, duration = (number(data, field) for field in data)
        except RequestError as exc:
            raise BodyUnavailable("rejected", str(exc)) from exc
        if (
            not 0.05 <= duration <= 2.0
            or abs((left + right) / 2) > self.gym.max_linear
            or abs((right - left) / self.gym.spacing) > self.gym.max_angular
        ):
            raise BodyUnavailable("rejected", "pulse exceeds body limits")
        before = self.observe()
        try:
            reply = self.gym.action(
                {**data, "session": self.token, "sequence": self.sequence + 1}
            )
        except RequestError as exc:
            if exc.code == 400:
                raise BodyUnavailable("rejected", "body rejected the request") from exc
            raise BodyUnavailable(
                "uncertain", "command completion unconfirmed. Some motion may have occurred."
            ) from exc
        self.sequence += 1
        elapsed = reply.get("command_elapsed")
        settled = reply.get("settled")
        if (
            not isinstance(settled, bool)
            or type(elapsed) not in (float, int)
            or not math.isfinite(elapsed)
            or elapsed < duration
        ):
            raise BodyUnavailable("uncertain", "command lacks confirmed stop feedback")
        # Require a sensor capture at or after the completed action, including
        # in browser modes where the gym returns an earlier scan.
        after = self.observe(minimum_capture=reply["time"])
        return {
            **after,
            "before": before,
            "settled": settled,
            "command_elapsed": elapsed,
        }

    def close(self) -> None:
        token, self.token = self.token, None
        if token is not None:
            try:
                self.gym.stop({"session": token})
            except RequestError:
                LOG.warning("Body stop not acknowledged; gym guard expires motion")
