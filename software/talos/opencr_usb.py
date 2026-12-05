"""Pi-side USB client for the Skala OpenCR bench firmware."""

import argparse
import math
import re
import select
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import serial


HEARTBEAT_INTERVAL = 0.05
STATUS_TIMEOUT = 1.5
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


def find_port() -> str:
    ports = list(Path("/dev/serial/by-id").glob("usb-ROBOTIS_OpenCR*"))
    if len(ports) != 1:
        raise RuntimeError(f"Expected one OpenCR USB device, found {len(ports)}. Specify --port.")
    return str(ports[0])


class OpenCR:
    def __init__(self, connection: serial.Serial):
        self.connection = connection
        self.partial_line = b""

    def read_line(self, timeout: float = 0.02) -> bytes | None:
        if b"\n" not in self.partial_line:
            readable, _, _ = select.select([self.connection], [], [], timeout)
            if not readable:
                return None
            self.partial_line += self.connection.read(256)
            if b"\n" not in self.partial_line and len(self.partial_line) >= 128:
                self.partial_line = b""
        line, separator, remainder = self.partial_line.partition(b"\n")
        if not separator:
            return None
        self.partial_line = remainder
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
        print(initial.line, flush=True)
        if initial.armed or not initial.stop_closed or initial.latched:
            raise RuntimeError("Arming requires a disarmed board, closed D8, and a clear stop latch")

    def request_arm(self) -> Status:
        self.send(b"ARM\n")
        status = self.wait_for_status(0.2, armed=True)
        if not status.stop_closed or status.latched:
            raise RuntimeError("OpenCR reports an active stop while armed")
        print(status.line, flush=True)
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

    def inventory(self, motor_id: int) -> None:
        self.require_disarmed()
        next_query = time.monotonic()
        deadline = next_query + 1
        while (now := time.monotonic()) < deadline:
            if now >= next_query:
                self.send(b"CAPS\n")
                next_query = now + 0.2
            if self.read_line() == b"inventory supported":
                break
        else:
            raise RuntimeError("Installed OpenCR firmware does not advertise motor inventory")

        try:
            self.request_arm()
            self.send(f"READ{motor_id}\n".encode("ascii"))
            next_heartbeat = time.monotonic()
            deadline = next_heartbeat + 4
            while (now := time.monotonic()) < deadline:
                if now >= next_heartbeat:
                    self.send(b"KEEPALIVE\n")
                    next_heartbeat = now + HEARTBEAT_INTERVAL
                line = self.read_line()
                if line is None:
                    continue
                report = self.parse_status(line)
                if report is not None and (not report.armed or not report.stop_closed or report.latched):
                    raise RuntimeError("OpenCR stopped during motor inventory")
                if line.startswith(b"inventory "):
                    print(line.decode("ascii"), flush=True)
                    if line.startswith(b"inventory error "):
                        raise RuntimeError("OpenCR failed to read the motor")
                    if line == b"inventory complete":
                        break
            else:
                raise RuntimeError("No complete motor inventory from the OpenCR")
        finally:
            self.request_disarm()
        print(self.wait_for_status(STATUS_TIMEOUT, armed=False).line, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="OpenCR device path (defaults to a unique ROBOTIS USB link)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Read one status without sending commands")
    hold = commands.add_parser("hold", help="Explicitly arm the USB-only bench setup for a fixed time")
    hold.add_argument("--seconds", type=float, required=True)
    inventory = commands.add_parser("inventory", help="Power and read one motor on the OpenCR bench bus")
    inventory.add_argument("--id", type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    if args.command == "hold" and (not math.isfinite(args.seconds) or args.seconds <= 0):
        hold.error("--seconds must be finite and positive")

    try:
        with serial.Serial(args.port or find_port(), 115200, timeout=0,
                           write_timeout=0.1, exclusive=True) as connection:
            board = OpenCR(connection)
            if args.command == "status":
                print(board.wait_for_status(3).line)
            elif args.command == "hold":
                board.hold_armed(args.seconds)
            else:
                board.inventory(args.id)
    except KeyboardInterrupt:
        return 130
    except (RuntimeError, serial.SerialException) as error:
        print(f"OpenCR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
