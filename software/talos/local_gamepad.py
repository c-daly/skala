"""Local hold-to-drive controls for the commissioned two-track chassis."""

from opencr_usb import HEARTBEAT_INTERVAL
from remote_drive import METRES_PER_VELOCITY_UNIT, TRACK_SPACING_M
from dualshock_input import STICK_DEADZONE


# Nine XL430 velocity units are the setting used for the verified 2 rpm jog.
MAX_TRACK_SPEED = 9 * METRES_PER_VELOCITY_UNIT


def stick_axis(value):
    magnitude = abs(value)
    if magnitude <= STICK_DEADZONE:
        return 0.0
    scaled = (min(magnitude, 1.0) - STICK_DEADZONE) / (1.0 - STICK_DEADZONE)
    return scaled if value > 0 else -scaled


def stick_velocity(forward, turn):
    forward, turn = stick_axis(forward), stick_axis(turn)
    # Reserve room for both tracks when steering and driving together.
    scale = MAX_TRACK_SPEED / max(1.0, abs(forward) + abs(turn))
    return forward * scale, turn * scale * 2.0 / TRACK_SPACING_M


class LocalGamepad:
    def __init__(self, input_device, drive, report):
        self.input = input_device
        self.drive = drive
        self.report = report
        self.opened = False
        self.retry_at = 0.0
        self.last_error = None
        self.can_press = False
        self.engaged = False
        self.next_command = 0.0

    def stop(self, reason):
        self.can_press = False
        self.engaged = False
        self.next_command = 0.0
        if self.drive.phase != "disarmed":
            self.drive.disarm(reason)

    def close(self):
        self.stop("gamepad closed")
        self.input.close()
        self.opened = False

    def tick(self, status, last_status, now):
        try:
            if not self.opened:
                if now < self.retry_at:
                    return
                self.input.open()
                self.opened = True
                self.last_error = None
                self.report("Gamepad connected. Return the direction control to neutral and release L1.")
            state = self.input.poll()
        except OSError as error:
            self.close()
            self.retry_at = now + 1.0
            if str(error) != self.last_error:
                self.last_error = str(error)
                self.report(f"Gamepad unavailable: {error}")
            return

        if not state.ready or state.stop:
            self.stop("gamepad stop button" if state.stop else "waiting for fresh controller reports")
            return
        forward, yaw = stick_velocity(state.forward, state.turn)
        if not state.held:
            self.stop("L1 released")
            self.can_press = forward == 0.0 and yaw == 0.0
            return
        if self.can_press:
            self.can_press = False
            if forward == 0.0 and yaw == 0.0:
                self.drive.arm(status, last_status, now)
                self.engaged = self.drive.phase != "disarmed"
        if self.engaged and self.drive.phase == "ready":
            if now >= self.next_command:
                self.drive.command(forward, yaw, (), now, now)
                self.next_command = now + HEARTBEAT_INTERVAL
        elif self.drive.phase == "disarmed":
            self.engaged = False
