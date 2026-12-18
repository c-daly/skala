"""Pi-side USB client for the Skala OpenCR bench firmware."""

import argparse
import hashlib
import json
import math
import os
import re
import select
import socket
import struct
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass

import serial
from robot_ports import device_port


HEARTBEAT_INTERVAL = 0.05
STATUS_TIMEOUT = 1.5
MAX_REPLY_LINE_BYTES = 1024  # Wire bytes before LF, including an optional CR.
ROM_POLL_INTERVAL = 0.17
OPENCR_ROM_ID = bytes.fromhex("79 01 04 49 79")
PING_RATES = (9600, 57600, 115200, 1000000, 2000000, 3000000, 4000000, 4500000)
TRACK_SETTINGS = {
    "operating-mode": (11, 1, (1, 3)),
    "drive-mode": (10, 1, (0, 1)),
    "watchdog": (98, 1, range(26)),
    "profile-acceleration": (108, 4, range(1, 11)),
}
STATUS_LINE = re.compile(
    rb"bench (disarmed|armed) sw1=(released|pressed) sw2=(released|pressed) "
    rb"d8=(closed|open) d7=(low|high) simulated_stop=(clear|latched)"
)


@dataclass(frozen=True)
class Status:
    armed: bool
    stop_closed: bool
    latched: bool
    line: str


@dataclass(frozen=True)
class BootProbe:
    mode: str
    status: Status | None = None
    sync_replies: tuple[bytes, ...] = ()
    id_reply: bytes | None = None
    sync_attempts: int | None = None
    previous_id_bytes: int = 0

    @property
    def reply_bytes(self) -> int:
        return sum(map(len, self.sync_replies)) + self.previous_id_bytes + len(self.id_reply or b"")


class MotorQueryError(RuntimeError):
    """The controller completed a motor transaction with a bus or register error."""


def find_port() -> str:
    return device_port("opencr")


def stop_endpoint(port: str) -> bytes:
    device = hashlib.sha256(os.fsencode(os.path.realpath(port))).hexdigest()[:20]
    return f"\0skala-opencr-{os.getuid()}-{device}".encode()


@contextmanager
def control_connection(port: str, command: str, *, j3_baud: int | None = None):
    # Deliver an interrupt to the current Pi client without a second UART writer.
    interrupt = command in ("stop", "disarm")
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as local:
        if interrupt:
            try:
                local.sendto(command.upper().encode(), stop_endpoint(port))
            except (ConnectionRefusedError, FileNotFoundError):
                pass
        until = time.monotonic() + (2 if interrupt else 0)
        while True:
            try:
                uart = serial.Serial(port, j3_baud or 115200,
                                     parity=serial.PARITY_EVEN if j3_baud else serial.PARITY_NONE,
                                     timeout=0, write_timeout=0 if j3_baud else 0.1, exclusive=True)
                break
            except serial.SerialException:
                if time.monotonic() >= until:
                    raise
                time.sleep(0.05)
        with uart:
            local.setsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED, 1)
            local.bind(stop_endpoint(port))
            local.setblocking(False)
            board = OpenCR(uart)
            board.interrupt_socket = local
            yield board


class OpenCR:
    def __init__(self, connection: serial.Serial):
        self.connection = connection
        self.partial_line = b""
        self.discarding_line = False
        self.interrupt_socket = None
        self.report = lambda message: print(message, flush=True)

    def read_line(self, timeout: float = 0.02) -> bytes | None:
        if self.interrupt_socket is not None:
            try:
                message, metadata, _, _ = self.interrupt_socket.recvmsg(16, socket.CMSG_SPACE(12))
            except BlockingIOError:
                message, metadata = b"", ()
            for level, kind, data in metadata:
                if (level == socket.SOL_SOCKET and kind == socket.SCM_CREDENTIALS
                        and struct.unpack("3i", data)[1] == os.getuid()
                        and message in (b"STOP", b"DISARM")):
                    self.send(message + b"\n")
                    raise RuntimeError(f"Local operator requested {message.decode()}")
        if b"\n" not in self.partial_line:
            readable, _, _ = select.select([self.connection], [], [], timeout)
            if not readable:
                return None
            self.partial_line += self.connection.read(256)
        line, separator, remainder = self.partial_line.partition(b"\n")
        if not separator:
            if self.discarding_line or len(line) > MAX_REPLY_LINE_BYTES:
                self.discarding_line = True
                self.partial_line = b""
            return None
        self.partial_line = remainder
        if self.discarding_line or len(line) > MAX_REPLY_LINE_BYTES:
            # Ignore the entire overlong record, even if its tail resembles a reply.
            self.discarding_line = False
            return None
        return line.rstrip(b"\r")

    @staticmethod
    def parse_status(line: bytes) -> Status | None:
        match = STATUS_LINE.fullmatch(line)
        if not match:
            return None
        mode, _, _, stop, output, latch = match.groups()
        armed = mode == b"armed"
        if armed != (output == b"high"):
            raise RuntimeError("OpenCR reports inconsistent arm and D7 states")
        return Status(armed, stop == b"closed", latch == b"latched", line.decode("ascii"))

    def read_status(self) -> Status | None:
        line = self.read_line()
        return self.parse_status(line) if line is not None else None

    def boot_mode(self, *, probe_j3: bool, baud: int = 38400) -> str:
        return self.probe_boot(probe_j3=probe_j3, baud=baud).mode

    def probe_boot(self, *, probe_j3: bool, baud: int = 38400) -> BootProbe:
        """Identify a live peer. A silent J3 does not identify the ROBOTIS loader."""
        # Existing application images send a status line once per second on D1.
        deadline = time.monotonic() + 2.2
        while time.monotonic() < deadline:
            status = self.read_status()
            if status is not None:
                return BootProbe("application", status=status)
        if not probe_j3:
            return BootProbe("unknown")

        # AN3155 sync and read-only GET ID. Two sync bytes also handle a ROM
        # already waiting for a command/complement pair at this baud.
        uart = self.connection
        uart.apply_settings({"baudrate": baud, "parity": serial.PARITY_EVEN, "timeout": 0.5})
        uart.reset_input_buffer()
        replies = []
        for _ in range(2):
            self.send(b"\x7f")
            sync = uart.read(1)
            replies.append(sync)
            if sync in (b"\x79", b"\x1f"):
                break
            if sync:
                return BootProbe("unknown", sync_replies=tuple(replies))
        else:
            return BootProbe("unknown", sync_replies=tuple(replies))
        self.send(b"\x02\xfd")
        # Both ACKs, the length field and OpenCR's 0x0449 product ID.
        result = uart.read(5)
        mode = "stm32_rom" if result == OPENCR_ROM_ID else "unknown"
        return BootProbe(mode, sync_replies=tuple(replies), id_reply=result)

    def wait_for_rom(self, seconds: float) -> BootProbe:
        """Poll across reset on an already-open nonblocking 8E1 J3 connection."""
        uart = self.connection
        deadline = time.monotonic() + seconds

        def read_until(size: int, until: float) -> bytes:
            data = bytearray()
            while len(data) < size:
                remaining = until - time.monotonic()
                if remaining <= 0 or not select.select([uart], [], [], remaining)[0]:
                    break
                data.extend(uart.read(size - len(data)))
            return bytes(data)

        uart.reset_input_buffer()
        replies = []
        identity = None
        attempts = 0
        previous_id_bytes = 0
        next_report = time.monotonic() + 5
        while (now := time.monotonic()) < deadline:
            if now >= next_report:
                self.report(f"Waiting for the OpenCR chip ID on J3 ({deadline - now:.0f}s left).")
                next_report = now + 5
            next_poll = min(now + ROM_POLL_INTERVAL, deadline)
            self.send(b"\x7f")
            attempts += 1
            sync = read_until(1, next_poll)
            if sync:
                replies.append(sync)
            if sync in (b"\x79", b"\x1f") and time.monotonic() < deadline:
                self.send(b"\x02\xfd")
                previous_id_bytes += len(identity or b"")
                identity = read_until(len(OPENCR_ROM_ID), min(time.monotonic() + ROM_POLL_INTERVAL, deadline))
                if identity == OPENCR_ROM_ID:
                    break
            delay = next_poll - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        mode = "stm32_rom" if identity == OPENCR_ROM_ID else "unknown"
        return BootProbe(mode, sync_replies=tuple(replies), id_reply=identity,
                         sync_attempts=attempts, previous_id_bytes=previous_id_bytes)

    def wait_for_status(self, timeout: float, *, armed: bool | None = None) -> Status:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.read_status()
            if status is not None and (armed is None or status.armed == armed):
                return status
        if armed is None:
            raise RuntimeError("No status from the OpenCR D7 bench firmware")
        state = "arming" if armed else "disarm"
        raise RuntimeError(f"OpenCR did not confirm {state}")

    def send(self, command: bytes) -> None:
        if self.connection.write(command) != len(command):
            raise serial.SerialTimeoutException("Incomplete OpenCR command")

    def require_disarmed(self) -> None:
        initial = self.wait_for_status(3)
        self.report(initial.line)
        if initial.armed or not initial.stop_closed or initial.latched:
            raise RuntimeError("Arming requires a disarmed board, closed D8, and a clear stop latch")

    def request_arm(self) -> Status:
        self.send(b"ARM\n")
        status = self.wait_for_status(0.2, armed=True)
        if not status.stop_closed or status.latched:
            raise RuntimeError("OpenCR reports an active stop while armed")
        self.report(status.line)
        return status

    def request_disarm(self) -> None:
        # The controller timeout also covers abrupt process or USB loss.
        try:
            self.send(b"DISARM\n")
        except serial.SerialException as error:
            print(f"Could not send DISARM: {error}", file=sys.stderr)

    def hold_armed(self, seconds: float) -> None:
        self.require_disarmed()
        try:
            status = self.request_arm()

            next_heartbeat = time.monotonic()
            last_status = next_heartbeat
            deadline = next_heartbeat + seconds
            while (now := time.monotonic()) < deadline:
                if now - last_status >= STATUS_TIMEOUT:
                    raise RuntimeError("OpenCR status stopped arriving")
                if now >= next_heartbeat:
                    self.send(b"KEEPALIVE\n")
                    next_heartbeat = now + HEARTBEAT_INTERVAL

                report = self.read_status()
                if report is None:
                    continue
                last_status = time.monotonic()
                if report != status:
                    print(report.line, flush=True)
                    status = report
                if not report.armed or not report.stop_closed or report.latched:
                    raise RuntimeError("OpenCR left the armed state")
        finally:
            self.request_disarm()

        status = self.wait_for_status(STATUS_TIMEOUT, armed=False)
        print(status.line, flush=True)

    def diagnostics(self) -> None:
        """Read the board's retained evidence without clearing the stop or arming."""
        self.send(b"DIAG?\n")
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            line = self.read_line()
            if line == b"diagnostics complete":
                return
            if line and line.startswith((b"stop ", b"board ", b"gpio ", b"input ", b"event ",
                                         b"bus ", b"ping ", b"rx ", b"motor ")):
                print(line.decode("ascii"), flush=True)
        raise RuntimeError("No complete diagnostic report. DIAG? requires a disarmed diagnostic firmware build.")

    @contextmanager
    def track_session(self):
        self.require_disarmed()
        self.send(b"TRACK?\n")
        self.expect(b"track supported", heartbeat=False)
        try:
            self.request_arm()
            self.send(b"TRACK\n")
            self.expect(b"track ready", timeout=3)
            yield
        finally:
            self.request_disarm()
            print(self.wait_for_status(STATUS_TIMEOUT, armed=False).line, flush=True)

    def expect(self, prefix: bytes, timeout: float = 1.5, *, heartbeat: bool = True) -> bytes:
        start = time.monotonic()
        next_heartbeat = start
        while (now := time.monotonic()) - start < timeout:
            if heartbeat and now >= next_heartbeat:
                self.send(b"KEEPALIVE\n")
                next_heartbeat = now + HEARTBEAT_INTERVAL
            line = self.read_line()
            if line is None:
                continue
            if line.startswith((b"track fault", b"track error")):
                raise RuntimeError(line.decode("ascii"))
            if line.startswith(prefix):
                return line
            if line.startswith(b"track warning"):
                print(line.decode("ascii"), flush=True)
            status = self.parse_status(line)
            if heartbeat and status and (not status.armed or status.latched):
                raise RuntimeError(status.line)
        raise RuntimeError(f"Timed out waiting for {prefix.decode('ascii')}")

    def exchange(self, command: str, prefix: bytes) -> bytes:
        self.send(command.encode("ascii") + b"\n")
        return self.expect(prefix)

    def track_command(self, args) -> None:
        with self.track_session():
            if getattr(args, "baud", 57600) != 57600:
                self.exchange(f"BAUD {args.baud}", b"track baud set")
            if args.command == "read":
                line = self.exchange(f"GET {args.id} {args.address} {args.width}", b"track value ")
                print(line.decode("ascii"), flush=True)
            elif args.command == "set":
                address, width, choices = TRACK_SETTINGS[args.setting]
                if args.value not in choices:
                    raise ValueError(f"Unsupported {args.setting} value {args.value}")
                self.exchange(f"SET {args.id} {address} {width} {args.value}", b"track configured")
                print(f"Verified ID {args.id} {args.setting}={args.value}", flush=True)
            elif args.command == "configure-velocity":
                for motor_id in (1, 2):
                    self.exchange(f"SET {motor_id} 11 1 1", b"track configured")
                    print(f"Verified ID {motor_id} operating_mode=1", flush=True)
            elif args.command == "reboot-motor":
                self.exchange(f"REBOOT {args.id}", b"track rebooted")
                print(f"Motor {args.id} acknowledged reboot", flush=True)
            elif args.command == "identify":
                self.exchange(f"SET {args.id} 65 1 1", b"track configured")
                print(f"ID {args.id} LED on", flush=True)
                self.sample_tracks([args.id], args.seconds)
                self.exchange(f"SET {args.id} 65 1 0", b"track configured")
            elif args.command == "feedback":
                self.sample_tracks([args.id] if args.id else [1, 2], args.seconds)
            else:
                self.drive_tracks(args)

    def sample_tracks(self, ids: list[int], seconds: float) -> None:
        end = time.monotonic() + seconds
        while True:
            for motor_id in ids:
                line = self.exchange(f"FB {motor_id}", b"track feedback")
                print(line.decode("ascii"), flush=True)
            if time.monotonic() >= end:
                return
            time.sleep(HEARTBEAT_INTERVAL)

    def drive_tracks(self, args) -> None:
        if args.command == "jog":
            speeds = (args.rpm if args.id == 1 else 0, args.rpm if args.id == 2 else 0)
        else:
            speeds = (args.id1_rpm, args.id2_rpm)
        units = [max(-21, min(21, round(rpm / 0.229))) for rpm in speeds]
        self.exchange("ENABLE", b"track enabled")
        frame = f"KEEPALIVE\nVEL {units[0]} {units[1]}\n".encode("ascii")
        next_command = start = time.monotonic()
        last_feedback = {1: start, 2: start}
        while (now := time.monotonic()) - start < args.seconds:
            if now - min(last_feedback.values()) > 0.4:
                raise RuntimeError("Drive feedback stopped")
            if now >= next_command:
                self.send(frame)
                next_command = now + HEARTBEAT_INTERVAL
            line = self.read_line()
            if not line:
                continue
            if line.startswith(b"track feedback id="):
                motor_id = int(line.split()[2].split(b"=")[1])
                last_feedback[motor_id] = now
                print(line.decode("ascii"), flush=True)
            elif line.startswith((b"track fault", b"track error")):
                raise RuntimeError(line.decode("ascii"))
            else:
                status = self.parse_status(line)
                if status and (not status.armed or status.latched):
                    raise RuntimeError(status.line)
        self.send(b"ZERO\n")

    def assign_second_id(self) -> None:
        self._run_motor_query("assignment", b"ASSIGN2?\n", b"ASSIGN2\n", 5)

    def inventory(self, motor_id: int, baud: int = 1000000) -> list[bytes]:
        if baud == 57600:
            return self._run_motor_query("inventory", b"READ57?\n", f"READ57 {motor_id}\n".encode("ascii"), 4)
        if motor_id in (1, 2):
            command = f"READ{motor_id}\n"
        else:
            self.diagnostics()  # Confirm extended commands before powering the bus.
            command = f"READ {motor_id}\n"
        return self._run_motor_query("inventory", b"CAPS\n", command.encode("ascii"), 4)

    def discover(self, baud: int | None = None) -> list[bytes]:
        """Collect broadcast ping replies at the XL430 default and TurtleBot3 rates."""
        command = b"DISCOVER\n"
        if baud is not None:
            self.diagnostics()
            command = f"PING {baud}\n".encode("ascii")
        return self._run_motor_query("discovery", b"DISCOVER?\n", command, 8)

    def _run_motor_query(self, name: str, capability: bytes, command: bytes, timeout: float) -> list[bytes]:
        label = name.encode("ascii")
        lines = []
        self.require_disarmed()
        next_query = time.monotonic()
        deadline = next_query + 1
        while (now := time.monotonic()) < deadline:
            if now >= next_query:
                self.send(capability)
                next_query = now + 0.2
            if self.read_line() == label + b" supported":
                break
        else:
            raise RuntimeError(f"Installed OpenCR firmware does not advertise motor {name}")

        try:
            self.request_arm()
            self.send(command)
            next_heartbeat = time.monotonic()
            deadline = next_heartbeat + timeout
            while (now := time.monotonic()) < deadline:
                if now >= next_heartbeat:
                    self.send(b"KEEPALIVE\n")
                    next_heartbeat = now + HEARTBEAT_INTERVAL
                line = self.read_line()
                if line is None:
                    continue
                report = self.parse_status(line)
                if report is not None and (not report.armed or not report.stop_closed or report.latched):
                    raise RuntimeError(f"OpenCR stopped during motor {name}")
                if line.startswith(label + b" "):
                    self.report(line.decode("ascii"))
                    lines.append(line)
                    if line.startswith(label + b" error "):
                        raise MotorQueryError(line.decode("ascii"))
                    if line == label + b" complete":
                        break
            else:
                raise RuntimeError(f"No complete motor {name} from the OpenCR")
        finally:
            self.request_disarm()
            self.report(self.wait_for_status(STATUS_TIMEOUT, armed=False).line)
        return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="OpenCR device path (defaults to a unique ROBOTIS USB link)")
    commands = parser.add_subparsers(dest="command", required=True)
    boot = commands.add_parser("boot-mode", help="Report boot_mode and flash_ready as JSON")
    boot.add_argument("--j3", action="store_true", help="Also try the read-only STM32 ID handshake on J3")
    boot.add_argument("--baud", type=int, choices=(38400, 115200), default=38400,
                      help="J3 baud rate, including 115200 for a previously synchronized session")
    commands.add_parser("status", help="Read one status without sending commands")
    commands.add_parser("diagnostics", help="Read stop inputs and the last motor scan while disarmed")
    commands.add_parser("assign-second-id", help="Assign ID 2 to the isolated XL430 at ID 1, at 57,600 baud")
    discover = commands.add_parser("discover", help="Temporarily power the bus and collect motor ping replies")
    discover.add_argument("--baud", type=int, choices=PING_RATES, help="Test one rate (default: 57,600 and 1,000,000)")
    hold = commands.add_parser("hold", help="Explicitly arm the USB-only bench setup for a fixed time")
    hold.add_argument("--seconds", type=float, required=True)
    inventory = commands.add_parser("inventory", help="Power and read one motor on the OpenCR bench bus")
    inventory.add_argument("--id", type=int, metavar="0..252", choices=range(253), required=True)
    inventory.add_argument("--baud", type=int, choices=(57600, 1000000), default=1000000)
    for name in ("info", "power", "imu", "stop", "disarm"):
        commands.add_parser(name)
    commands.add_parser("configure-velocity", help="Set and verify operating mode 1 on IDs 1 and 2 with torque off")
    read = commands.add_parser("read", help="Read an unsigned XL430 control-table register")
    read.add_argument("--id", type=int, choices=range(253), metavar="0..252", required=True)
    read.add_argument("--address", type=int, choices=range(1021), metavar="0..1020", required=True)
    read.add_argument("--width", type=int, choices=(1, 2, 4), required=True)
    read.add_argument("--baud", type=int, choices=PING_RATES, default=57600)
    setting = commands.add_parser("set", help="Write and read back a supported setting with torque off")
    setting.add_argument("setting", choices=TRACK_SETTINGS)
    setting.add_argument("value", type=int)
    identify = commands.add_parser("identify", help="Light one motor LED while reporting its encoder")
    reboot = commands.add_parser("reboot-motor", help="Request a torque-off reboot of one motor")
    feedback = commands.add_parser("feedback", help="Sample track encoders, velocities, load, voltage and temperature")
    jog = commands.add_parser("jog", help="Apply a timed signed speed to one motor with the other goal at zero")
    drive = commands.add_parser("drive", help="Apply two signed motor speeds for a bounded interval")
    for command in (setting, identify, reboot, jog, feedback):
        command.add_argument("--id", type=int, choices=(1, 2), required=command is not feedback)
    for command in (identify, feedback, jog, drive):
        command.add_argument("--seconds", type=float, required=command in (jog, drive),
                             default=2 if command is identify else 0.1)
    jog.add_argument("--rpm", type=float, required=True)
    drive.add_argument("--id1-rpm", type=float, required=True)
    drive.add_argument("--id2-rpm", type=float, required=True)
    args = parser.parse_args()
    if args.command in ("identify", "feedback", "jog", "drive"):
        if not math.isfinite(args.seconds) or not 0 < args.seconds <= 60:
            parser.error("--seconds must be greater than zero and at most 60")
    for key in ("rpm", "id1_rpm", "id2_rpm"):
        speed = getattr(args, key, 0)
        if not math.isfinite(speed) or abs(speed) > 5:
            parser.error("track speed must be finite and within ±5 rpm")
    if args.command == "set" and args.value not in TRACK_SETTINGS[args.setting][2]:
        parser.error("value outside supported range")
    if args.command == "hold" and (not math.isfinite(args.seconds) or args.seconds <= 0):
        hold.error("--seconds must be finite and positive")

    try:
        with control_connection(args.port or find_port(), args.command) as board:
            if args.command == "boot-mode":
                mode = board.boot_mode(probe_j3=args.j3, baud=args.baud)
                print(json.dumps({"boot_mode": mode, "flash_ready": mode == "stm32_rom"}))
                return 0 if mode == ("stm32_rom" if args.j3 else "application") else 1
            elif args.command == "status":
                print(board.wait_for_status(3).line)
            elif args.command in ("info", "power", "imu"):
                request, prefix = {"info": (b"HELP", b"skala-track "), "power": (b"POWER?", b"power "),
                                   "imu": (b"IMU", b"imu ")}[args.command]
                board.send(request + b"\n")
                print(board.expect(prefix, timeout=5, heartbeat=False).decode("ascii"))
            elif args.command in ("stop", "disarm"):
                board.send(args.command.upper().encode() + b"\n")
                status = board.wait_for_status(STATUS_TIMEOUT, armed=False)
                if args.command == "stop" and not status.latched:
                    raise RuntimeError("OpenCR did not confirm a latched stop")
                print(status.line)
            elif args.command in ("set", "read", "feedback", "identify", "reboot-motor",
                                  "configure-velocity", "drive", "jog"):
                board.track_command(args)
            elif args.command == "diagnostics":
                board.diagnostics()
            elif args.command == "discover":
                board.discover(args.baud)
            elif args.command == "assign-second-id":
                board.assign_second_id()
            elif args.command == "hold":
                board.hold_armed(args.seconds)
            else:
                board.inventory(args.id, args.baud)
    except KeyboardInterrupt:
        return 130
    except (RuntimeError, OSError) as error:
        if args.command == "boot-mode":
            print(json.dumps({"boot_mode": "unknown", "flash_ready": False}))
        print(f"OpenCR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
