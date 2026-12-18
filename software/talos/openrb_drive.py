"""Drive the two commissioned XL430s through the OpenRB USB bridge."""

import fcntl
import math
import termios
import time

from remote_drive import COMMAND_TIMEOUT, track_goals


MOTORS = (1, 2)
ZERO = (0, 0)
WATCHDOG = (10, 10)  # Units of 20 ms on the XL430.
MAX_GOAL = 9
DRIVE_INTERVAL = 0.05
MAX_DRIVE_GAP = 0.15
RETRY_INTERVAL = 2.0


class MotorBus:
    """Exclusively own the identified serial device and check every SDK response."""

    def __init__(self, path):
        from dynamixel_sdk import GroupSyncWrite, PacketHandler, PortHandler

        self.group_write = GroupSyncWrite
        self.packet = PacketHandler(2.0)
        self.port = PortHandler(str(path))
        try:
            if not self.port.setBaudRate(57600):
                raise OSError(f"Could not open {path} at 57600 baud")
            self.port.ser.exclusive = True
            fcntl.ioctl(self.port.ser.fileno(), termios.TIOCEXCL)
            self.port.ser.write_timeout = 0.05
        except Exception:
            self.close()
            raise

    def close(self):
        if self.port.is_open:
            self.port.closePort()

    def check(self, result, error, operation):
        if result != 0 or error:
            raise OSError(f"{operation}: {self.packet.getTxRxResult(result)}, device error {error}")

    def block(self, motor, address, width):
        data, result, error = self.packet.readTxRx(self.port, motor, address, width)
        self.check(result, error, f"read ID {motor} register {address}")
        if len(data) != width:
            raise OSError(f"Short read from ID {motor} register {address}")
        return bytes(data)

    def verify_identity(self, motor):
        header = self.block(motor, 0, 14)
        model = int.from_bytes(header[:2], "little")
        if (model != 1060 or header[6] < 45 or header[7] != motor
                or header[8] != 1 or header[10:14] != bytes((0, 1, 255, 2))):
            raise ValueError(f"ID {motor}: expected XL430, 57600 baud, velocity mode, "
                             f"normal direction, no secondary ID, protocol 2; got {header.hex()}")
        if self.block(motor, 60, 1) != b"\x00":
            raise ValueError(f"ID {motor}: unexpected startup configuration")

    def feedback(self, motor):
        data = self.block(motor, 64, 83)

        def signed(address, width):
            offset = address - 64
            return int.from_bytes(data[offset:offset+width], "little", signed=True)

        return dict(torque=data[0], error=data[6], watchdog=data[34], goal=signed(104, 4),
                    pwm=signed(124, 2), load=signed(126, 2), velocity=signed(128, 4),
                    position=signed(132, 4), decivolts=signed(144, 2), temp_c=data[82])

    def write_pair(self, address, width, values):
        packet = self.group_write(self.port, self.packet, address, width)
        for motor, value in zip(MOTORS, values, strict=True):
            if not packet.addParam(motor, list(value.to_bytes(width, "little", signed=True))):
                raise RuntimeError(f"Could not encode ID {motor} register {address}")
        self.check(packet.txPacket(), 0, f"paired write register {address}")

    def checked_pair(self, address, width, values):
        self.write_pair(address, width, values)
        for motor, expected in zip(MOTORS, values, strict=True):
            actual = int.from_bytes(self.block(motor, address, width), "little", signed=True)
            if actual != expected:
                raise OSError(f"ID {motor} register {address}: expected {expected}, got {actual}")

    def stop_both(self):
        # An unplug can leave the SDK marked busy after an exception unwinds.
        self.port.is_using = False
        try:
            self.write_pair(64, 1, ZERO)
        except (OSError, RuntimeError):
            pass  # Independently attempt each addressed stop even if the broadcast failed.
        errors = []
        for motor in MOTORS:
            self.port.is_using = False
            try:
                result, error = self.packet.write1ByteTxRx(self.port, motor, 64, 0)
                self.check(result, error, f"disable torque on ID {motor}")
                if self.block(motor, 64, 1) != b"\x00":
                    raise OSError(f"ID {motor} torque remains enabled")
            except (OSError, RuntimeError) as exc:
                errors.append(str(exc))
        if errors:
            raise OSError("torque-off unconfirmed: " + ", ".join(errors))
        # A tripped watchdog locks goal registers. Clear it only with BOTH torques verified off.
        self.checked_pair(98, 1, ZERO)
        self.checked_pair(104, 4, ZERO)


class OpenRBDrive:
    def __init__(self, port_path, report, *, bus_factory=MotorBus, clock=time.monotonic):
        self.path = port_path
        self.report = report
        self._open = bus_factory
        self._clock = clock
        self.bus = None
        self.connected = False
        self.phase = "disarmed"
        self.reason = "waiting for OpenRB"
        self.goal = ZERO
        self.last_feedback = {}
        self.next_poll = 0.0
        self.deadline = self.enabled_since = self.last_cycle = 0.0
        self.last_input = float("-inf")

    def _state(self, phase, reason):
        if (phase, reason) != (self.phase, self.reason):
            self.phase, self.reason = phase, reason
            self.report(f"{phase}: {reason}")

    def _disconnect(self, reason):
        try:
            if self.bus is not None:
                self.bus.close()
        except OSError as exc:
            reason += f"; closing port: {exc}"
        self.bus = None
        self.connected = False
        self.goal = ZERO
        self.last_feedback.clear()
        # Stop all traffic for longer than the watchdog, even after a fast USB re-enumeration.
        self.next_poll = self._clock() + RETRY_INTERVAL
        self._state("disarmed", reason)

    def _feedback(self):
        pair = {}
        for motor in MOTORS:
            state = self.bus.feedback(motor)
            state["stamp"] = self._clock()
            pair[motor] = state
        self.last_feedback = pair
        return pair

    @staticmethod
    def _healthy(motor, state):
        if state["error"] or not 90 <= state["decivolts"] <= 120 or state["temp_c"] >= 50:
            raise ValueError(f"ID {motor} outside bench limits: {state}")

    def _idle(self):
        if self.bus is None:
            self.bus = self._open(self.path)
            for motor in MOTORS:
                self.bus.verify_identity(motor)
            self.connected = True
            self._state("disarmed", "OpenRB connected")
        pair = self._feedback()
        if any(s["torque"] or s["watchdog"] for s in pair.values()):
            self.bus.stop_both()
            self._feedback()
            self._state("disarmed", "cleared previous motor session; release L1")
        self.next_poll = self._clock() + 0.5

    def arm(self, status, last_status, now):
        if self.phase == "disarmed" and self.connected:
            self.goal = ZERO
            self.deadline = now + 1.5
            self._state("checking", "checking both tracks")

    def disarm(self, reason):
        self.goal = ZERO
        if self.bus is not None and self.phase in ("enabling", "ready"):
            try:
                self.bus.stop_both()
                self._feedback()
            except (ValueError, RuntimeError, OSError) as exc:
                self._disconnect(f"{reason}; stop verification failed: {exc}")
                return
        self.next_poll = self._clock() + 0.25 if self.connected else self.next_poll
        self._state("disarmed", reason)

    def _enable_step(self):
        if self.phase == "checking":
            for motor in MOTORS:
                self.bus.verify_identity(motor)
            pair = self._feedback()
            for motor, state in pair.items():
                self._healthy(motor, state)
                if state["velocity"] or state["torque"] or state["watchdog"]:
                    raise ValueError(f"ID {motor} must be stationary with torque and watchdog off")
            self.bus.checked_pair(104, 4, ZERO)
            self._state("enabling", "verified zero goals with torque off")
            return
        self.bus.checked_pair(98, 1, WATCHDOG)
        self.bus.checked_pair(64, 1, (1, 1))
        for motor, state in self._feedback().items():
            self._healthy(motor, state)
            if (state["torque"], state["watchdog"], state["goal"], state["velocity"]) != (1, 10, 0, 0):
                raise ValueError(f"ID {motor} failed zero-speed enable: {state}")
        self.last_cycle = self.enabled_since = self._clock()
        self.last_input = float("-inf")
        self.next_poll = self.enabled_since
        self.deadline = self.enabled_since + COMMAND_TIMEOUT
        self._state("ready", "both tracks enabled at zero")

    def command(self, forward, yaw, other_axes, received, now):
        if self.phase != "ready":
            return
        now = max(now, self._clock())
        if now >= self.deadline:
            self.disarm("operator command expired")
            return
        if (not math.isfinite(received) or received < self.enabled_since or received < self.last_input
                or not 0 <= now - received < COMMAND_TIMEOUT):
            return
        if any(other_axes):
            self.disarm("unsupported velocity axis")
            return
        try:
            goals = track_goals(forward, yaw, (2, -1))
        except ValueError as exc:
            self.disarm(str(exc))
            return
        scale = MAX_GOAL / max(MAX_GOAL, *map(abs, goals))
        self.goal = tuple(round(value * scale) for value in goals)
        self.last_input = received
        self.deadline = received + COMMAND_TIMEOUT

    def tick(self, last_status, now):
        # An input callback or a previous serial transaction may have used up
        # part of this iteration since the telemetry node took its timestamp.
        now = max(now, self._clock())
        try:
            if self.phase == "disarmed":
                if now >= self.next_poll:
                    self._idle()
                return
            if now >= self.deadline:
                self.disarm("operator command expired" if self.phase == "ready" else "enable timed out")
                return
            if self.phase != "ready":
                self._enable_step()
                return
            if now - self.last_cycle >= MAX_DRIVE_GAP:
                self.disarm("motor update delayed")
                return
            if now < self.next_poll:
                return
            self.bus.write_pair(104, 4, self.goal)
            for motor, state in self._feedback().items():
                self._healthy(motor, state)
                if (state["torque"] != 1 or state["watchdog"] != 10
                        or state["goal"] != self.goal[motor-1] or abs(state["velocity"]) > 25):
                    raise ValueError(f"ID {motor} drive feedback mismatch: {state}")
            if self._clock() >= min(self.deadline, now + MAX_DRIVE_GAP):
                self.disarm("operator or motor feedback expired")
                return
            self.last_cycle = now
            self.next_poll = now + DRIVE_INTERVAL
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            if self.phase != "disarmed":
                self.disarm(f"drive fault: {exc}")
                if not self.connected:
                    return
            self._disconnect(f"OpenRB fault: {exc}")

    def close(self):
        if self.phase != "disarmed":
            self.disarm("controller closed")
        self._disconnect(self.reason)
