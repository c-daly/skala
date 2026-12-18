"""Operate the two fixed tracks through the OpenCR track protocol."""

import math
import re

from opencr_usb import HEARTBEAT_INTERVAL, STATUS_TIMEOUT


# S1 CAD: 16 sprocket teeth, 12 mm link pitch, track centres at +/-143 mm.
METRES_PER_VELOCITY_UNIT = 16 * 0.012 * 0.229 / 60
TRACK_SPACING_M = 0.286
COMMAND_TIMEOUT = 0.2
FEEDBACK_ID = re.compile(rb"track feedback id=([12]) ms=\d+ position=-?\d+ velocity=-?\d+ "
                         rb"load=-?\d+ pwm=-?\d+ decivolts=\d+ temp_c=\d+ temp_warning=[01]")


def track_goals(forward, yaw, motors):
    differential = yaw * TRACK_SPACING_M / 2
    speeds = (forward - differential, forward + differential)
    if not all(map(math.isfinite, speeds)):
        raise ValueError("Nonfinite velocity")
    # Scale the pair together to preserve curvature at the firmware limit.
    scale = max(21 * METRES_PER_VELOCITY_UNIT, *map(abs, speeds))
    goals = [0, 0]
    for motor, speed in zip(motors, speeds):
        goals[abs(motor) - 1] = (1 if motor > 0 else -1) * round(speed / scale * 21)
    return tuple(goals)


class RemoteDrive:
    def __init__(self, motors, send, report):
        if sorted(map(abs, motors)) != [1, 2]:
            raise ValueError("Specify each motor ID once, signed for chassis-forward rotation")
        self.motors = motors
        self.send = send
        self.report = report
        self.phase = "disarmed"
        self.reason = "waiting for operator"
        self.goal = (0, 0)
        self.last_feedback = {}
        self.enabled_since = self.deadline = self.next_frame = 0.0

    def set_state(self, phase, reason):
        self.phase, self.reason = phase, reason
        self.report(f"{phase}: {reason}")

    def disarm(self, reason):
        was_active = self.phase != "disarmed"
        self.goal = (0, 0)
        self.set_state("disarmed", reason)
        if was_active:
            self.send(b"DISARM\n")

    def arm(self, status, last_status, now):
        if self.phase != "disarmed":
            return
        if (status is None or now - last_status >= STATUS_TIMEOUT or status.armed
                or status.latched or not status.stop_closed):
            self.set_state("disarmed", "need recent disarmed status, closed D8 and clear latch")
            return
        self.set_state("checking", "waiting for track firmware")
        self.deadline = now + 1.5
        self.send(b"TRACK?\n")

    def handle(self, line, status, now):
        if self.phase == "disarmed":
            return
        if line.startswith((b"track fault", b"track error")):
            self.disarm(line.decode("ascii", "replace"))
        elif status and (status.latched or not status.stop_closed):
            self.disarm("OpenCR stop active")
        elif status and self.phase == "arming" and status.armed:
            self.set_state("powering", "waiting for motor power")
            self.deadline = now + 2.5
            self.send(b"TRACK\n")
        elif status and self.phase in ("powering", "enabling", "ready") and not status.armed:
            self.disarm("OpenCR disarmed")
        elif self.phase == "checking" and line == b"track supported":
            self.set_state("arming", "waiting for OpenCR arm acknowledgement")
            self.deadline = now + 0.5
            self.next_frame = now
            self.send(b"ARM\n")
        elif self.phase == "powering" and line == b"track ready":
            self.set_state("enabling", "checking both motors")
            self.deadline = now + 1.5
            self.send(b"ENABLE\n")
        elif self.phase == "enabling" and line == b"track enabled":
            self.goal = (0, 0)
            self.enabled_since = now
            self.deadline = now + 15
            self.last_feedback = {1: now, 2: now}
            self.next_frame = now
            self.set_state("ready", "hold a direction")
        elif self.phase == "ready" and (match := FEEDBACK_ID.fullmatch(line)):
            self.last_feedback[int(match[1])] = now

    def command(self, forward, yaw, other_axes, received, now):
        if self.phase != "ready":
            return
        if now >= self.deadline:
            self.disarm("operator command expired")
            return
        if received < self.enabled_since or now - received >= COMMAND_TIMEOUT:
            return
        if any(other_axes):
            self.disarm("unsupported velocity axis")
            return
        try:
            self.goal = track_goals(forward, yaw, self.motors)
        except ValueError as error:
            self.disarm(str(error))
            return
        self.deadline = received + (COMMAND_TIMEOUT if any(self.goal) else 15)
        self.next_frame = now

    def tick(self, last_status, now):
        if self.phase == "disarmed":
            return
        if now >= self.deadline or now - last_status >= STATUS_TIMEOUT:
            self.disarm(f"{self.phase} timeout")
            return
        if self.phase == "ready" and now - min(self.last_feedback.values()) >= 0.4:
            self.disarm("motor feedback expired")
            return
        if self.phase == "checking" or now < self.next_frame:
            return
        frame = b"KEEPALIVE\n"
        if self.phase == "ready":
            frame += f"VEL {self.goal[0]} {self.goal[1]}\n".encode("ascii")
        self.send(frame)
        self.next_frame = now + HEARTBEAT_INTERVAL
