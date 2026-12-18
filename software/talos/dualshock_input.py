"""Read a Bluetooth DualShock 4 through Linux joydev without opening it for writing."""

import errno
import fcntl
import math
import os
import struct
import time
from dataclasses import dataclass
from pathlib import Path


EVENT = struct.Struct("=IhBB")
INPUT_EVENT = struct.Struct("@llHHi")
BUTTON, AXIS, INIT = 0x01, 0x02, 0x80
BLUETOOTH_DS4 = (0x0005, 0x054C, 0x09CC)
MAX_REPORT_AGE = 0.2
STICK_DEADZONE = 0.12
DIRECTION_AXES = {
    "stick": (0x00, 0x01),  # ABS_X, ABS_Y
    "dpad": (0x10, 0x11),   # ABS_HAT0X, ABS_HAT0Y
}


@dataclass(frozen=True)
class ControllerState:
    forward: float = 0.0
    turn: float = 0.0
    held: bool = False
    stop: bool = False
    ready: bool = False


@dataclass(frozen=True)
class SteeringCalibration:
    """Physical neutral travel on each side of one controller's left stick."""

    address: str
    right_neutral: float
    left_neutral: float = STICK_DEADZONE

    def __post_init__(self):
        if not all(0 < limit < 1 for limit in (self.right_neutral, self.left_neutral)):
            raise ValueError("Steering neutral limits must be between zero and one")

    def map_turn(self, turn):
        # Preserve full travel. The downstream deadzone then removes precisely
        # the measured neutral interval without taking an extra 12% off either side.
        limit = self.right_neutral if turn < 0 else self.left_neutral
        magnitude = abs(turn)
        if magnitude <= limit:
            scaled = STICK_DEADZONE * (magnitude / limit)
        else:
            travel = (magnitude - limit) / (1 - limit)
            scaled = STICK_DEADZONE + (1 - STICK_DEADZONE) * travel
        return math.copysign(scaled, turn)


def _identity(device):
    directory = device / "id"
    return tuple(int((directory / name).read_text().strip(), 16)
                 for name in ("bustype", "vendor", "product"))


def _discover():
    matches = []
    for node in Path("/sys/class/input").glob("js[0-9]*"):
        try:
            if _identity(node / "device") == BLUETOOTH_DS4:
                matches.append(Path("/dev/input") / node.name)
        except FileNotFoundError:
            continue  # Removed during enumeration.
    if not matches:
        raise OSError(errno.ENODEV, "Bluetooth DualShock 4 joystick is unavailable")
    if len(matches) > 1:
        raise OSError(errno.ENOTUNIQ, "Multiple DualShock 4 joysticks found; select a device path")
    return matches[0]


def _read_ioctl(fd, number, size):
    # Linux joydev _IOR('j', number, type) on the Pi.
    data = bytearray(size)
    fcntl.ioctl(fd, (2 << 30) | (size << 16) | (ord("j") << 8) | number, data)
    return data


def _input_device(fd):
    dev = os.fstat(fd).st_rdev
    return (Path(f"/sys/dev/char/{os.major(dev)}:{os.minor(dev)}") / "device").resolve(strict=True)


def _open_motion(joystick):
    # Each HID instance owns one "input" directory for all its Linux input nodes.
    for event in joystick.parent.glob("input*/event*"):
        if (event.parent / "name").read_text().strip() != "Wireless Controller Motion Sensors":
            continue
        path = Path("/dev/input") / event.name
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        except PermissionError as error:
            raise PermissionError(error.errno, f"Cannot read {path}; from the Skala repository run "
                                  "sudo scripts/install-skala-gamepad-rule") from error
        try:
            if _input_device(fd) != event.parent:
                raise OSError(errno.ENODEV, "DualShock 4 motion device changed during discovery")
            # EVIOCSCLOCKID applies only to this reader's timestamps.
            fcntl.ioctl(fd, 0x400445A0, struct.pack("=i", time.CLOCK_MONOTONIC))
        except BaseException:
            os.close(fd)
            raise
        return fd
    raise OSError(errno.ENODEV, "DualShock 4 companion motion sensor is unavailable")


def _events(fd, layout):
    for _ in range(16):
        try:
            data = os.read(fd, layout.size * 128)
        except BlockingIOError:
            return
        if not data or len(data) % layout.size:
            raise OSError(errno.ENODEV, "DualShock 4 input stream ended")
        yield from layout.iter_unpack(data)
    raise OSError(errno.EOVERFLOW, "DualShock 4 input queue did not drain")


def _control_map(fd, directions):
    axis_count = _read_ioctl(fd, 0x11, 1)[0]
    button_count = _read_ioctl(fd, 0x12, 1)[0]
    axes = _read_ioctl(fd, 0x32, 64)[:axis_count]
    buttons = struct.unpack("=512H", _read_ioctl(fd, 0x34, 1024))[:button_count]
    horizontal, vertical = DIRECTION_AXES[directions]
    try:
        return {
            (AXIS, axes.index(horizontal)): "turn",
            (AXIS, axes.index(vertical)): "forward",
            (BUTTON, buttons.index(0x136)): "held",  # BTN_TL, L1
            (BUTTON, buttons.index(0x131)): "stop",  # BTN_EAST, Circle
        }
    except ValueError as error:
        raise OSError(errno.ENODEV, f"Joystick lacks a required {directions}, L1 or Circle mapping") from error


class DualShockInput:
    def __init__(self, path=None, directions="stick", steering_calibration=None):
        if directions not in DIRECTION_AXES:
            raise ValueError("directions must be 'stick' or 'dpad'")
        self.path = path
        self.directions = directions
        self._steering_calibration = steering_calibration
        self._calibrate_turn = False
        self._fd = None
        self._motion_fd = None
        self._controls = {}
        self._values = {}
        self._l1_released = False
        self._last_poll = 0.0
        self._last_report = None
        self._device_time = None
        self._sample = None
        self._dropping = False
        self._was_ready = False

    def open(self):
        if self._fd is not None:
            return
        path = self.path if self.path is not None else _discover()
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            joystick = _input_device(fd)
            if self.path is None:
                # Check the opened device as well; js numbers can be reused on reconnect.
                if _identity(joystick) != BLUETOOTH_DS4:
                    raise OSError(errno.ENODEV, "DualShock 4 changed during discovery")
            self._controls = _control_map(fd, self.directions)
            self._calibrate_turn = (
                self.directions == "stick" and self._steering_calibration is not None
                and (joystick / "uniq").read_text().strip().lower()
                == self._steering_calibration.address.lower()
            )
            self._motion_fd = _open_motion(joystick)
        except BaseException:
            os.close(fd)
            raise
        self._fd = fd
        self._values.clear()
        self._l1_released = False
        self._last_poll = time.monotonic()
        self._last_report = self._device_time = self._sample = None
        self._dropping = False
        self._was_ready = False

    def close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
        if self._motion_fd is not None:
            os.close(self._motion_fd)
            self._motion_fd = None
        self._values.clear()
        self._l1_released = False

    def _motion_updates(self):
        interrupted = False
        for sec, usec, kind, code, value in _events(self._motion_fd, INPUT_EVENT):
            if kind == 0 and code == 3:  # SYN_DROPPED: discard through the next SYN_REPORT.
                self._dropping = True
                interrupted = True
                self._last_report = self._sample = self._device_time = None
            elif kind == 4 and code == 5 and not self._dropping:  # MSC_TIMESTAMP
                self._sample = (sec + usec / 1_000_000, value)
            elif kind == 0 and code == 0:
                if self._sample is not None:
                    timestamp, device_time = self._sample
                    if device_time != self._device_time:
                        if self._last_report is not None:
                            gap = timestamp - self._last_report
                            interrupted |= not 0 <= gap <= MAX_REPORT_AGE
                        self._last_report, self._device_time = timestamp, device_time
                self._sample = None
                self._dropping = False
        return interrupted

    def poll(self):
        """Drain pending events. Positive axes mean forward and left, respectively."""
        if self._fd is None:
            raise OSError(errno.EBADF, "DualShock 4 is closed")
        stop_seen = False
        released = False
        try:
            interrupted = self._motion_updates()
            for _, value, event_type, number in _events(self._fd, EVENT):
                kind = event_type & ~INIT
                init = bool(event_type & INIT)
                if init and kind == BUTTON and number == 0:
                    # joydev replays initial state after a queue overrun, too.
                    interrupted |= bool(self._values)
                    self._values.clear()
                    self._l1_released = False
                name = self._controls.get((kind, number))
                if name is None:
                    continue
                if kind == AXIS:
                    if self.directions == "dpad":
                        value = (value < 0) - (value > 0)
                    else:
                        value = min(1.0, -value / 32767)
                        if self._calibrate_turn and name == "turn":
                            value = self._steering_calibration.map_turn(value)
                elif name == "held":
                    if not value:
                        released |= bool(self._values.get("held"))
                        self._l1_released = True
                    elif init:
                        self._l1_released = False
                elif name == "stop":
                    stop_seen |= bool(value)
                self._values[name] = value
        except OSError:
            self.close()
            raise

        stop = stop_seen or bool(self._values.get("stop"))
        now = time.monotonic()
        interrupted |= now - self._last_poll > MAX_REPORT_AGE
        self._last_poll = now
        fresh = self._last_report is not None and 0 <= now - self._last_report <= MAX_REPORT_AGE
        ready = len(self._values) == 4 and fresh and not self._dropping and not interrupted
        if self._values.get("held") and (stop or released or not ready or not self._was_ready):
            self._l1_released = False
        self._was_ready = ready
        held = ready and self._l1_released and bool(self._values["held"])
        return ControllerState(
            forward=self._values.get("forward", 0.0),
            turn=self._values.get("turn", 0.0),
            held=held, stop=stop, ready=ready,
        )
