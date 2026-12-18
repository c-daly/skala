"""Check the local OpenCR link and the two fixed tracks. Print a dated JSON report."""

import argparse
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from datetime import datetime, timezone

from opencr_usb import MotorQueryError, control_connection, find_port


COMMISSIONED = Path(__file__).resolve().parents[2] / "config/robot/commissioned-motors.json"
DISCOVERED = re.compile(rb"discovery found baud=(\d+) id=(\d+) model=(\d+) firmware=(\d+) status=(\d+)")
REGISTER = re.compile(rb"inventory id=(\d+) address=(\d+) value=(\d+) alert=([01])")
REGISTER_NAMES = {0: "model", 6: "firmware", 7: "id", 11: "operating_mode",
                  64: "torque", 70: "hardware_error", 144: "decivolts", 146: "temperature_c"}
BOARD = re.compile(rb"board uptime_ms=(\d+) input_V=([\d.]+) d7=([01]) dxl_enable=([01])")


def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def progress(message):
    print(message, file=sys.stderr, flush=True)


def read_history(path, fallback):
    try:
        record = json.loads(path.read_text())
        if isinstance(record.get("motors"), list) and record.get("observed_at"):
            return record
    except FileNotFoundError:
        pass
    except (AttributeError, OSError, ValueError) as error:
        progress(f"Could not read previous inventory: {error}")
    return fallback


def save_history(path, record):
    path.parent.mkdir(exist_ok=True, parents=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(record, stream, indent=2)
            stream.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def runtime_features(board):
    board.send(b"DIAG?\nTRACK?\nDISCOVER?\nREAD57?\n")
    supported = set()
    power = None
    until = time.monotonic() + 1.0
    while time.monotonic() < until:
        line = board.read_line()
        if line in (b"track supported", b"discovery supported", b"inventory supported"):
            supported.add(line.split()[0].decode("ascii"))
        elif line and (match := BOARD.fullmatch(line)):
            power = {"input_volts": float(match[2]), "motor_rail_enabled": match[4] == b"1"}
    return sorted(supported), power


def check_motors(board, expected, result):
    live = {"broadcast_bauds": [57600, 1000000], "broadcast_replies": None,
            "addressed_checks": [], "expected_inventory_verified": False}
    result["live_motors"] = live
    progress("Broadcasting motor pings at 57600 and 1000000 baud.")
    lines = board.discover()
    replies = []
    for line in lines:
        if match := DISCOVERED.fullmatch(line):
            replies.append(dict(zip(("baud", "id", "model", "firmware", "status"),
                                    map(int, match.groups()))))
    live["broadcast_replies"] = replies
    live["invalid_broadcast_replies"] = lines.count(b"discovery invalid ping response")
    problems = []
    expected_ids = {item["id"] for item in expected}
    unexpected = sorted({item["id"] for item in replies} - expected_ids)
    if unexpected:
        problems.append(f"Additional motor IDs replied: {unexpected}")
    for target in expected:
        motor_id = target["id"]
        rates = {item["baud"] for item in replies if item["id"] == motor_id}
        baud = target["baud"] if target["baud"] in rates or not rates else min(rates)
        progress(f"Reading motor ID {motor_id} at {baud} baud.")
        record = {"requested_id": motor_id, "baud": baud, "verified": False}
        live["addressed_checks"].append(record)
        try:
            lines = board.inventory(motor_id, baud)
        except MotorQueryError as error:
            record["error"] = str(error)
            problems.append(f"ID {motor_id}: {error}")
            continue
        for line in lines:
            if match := REGISTER.fullmatch(line):
                responder, address, value, alert = map(int, match.groups())
                if responder != motor_id:
                    raise RuntimeError(f"Inventory for ID {motor_id} included ID {responder}")
                if address in REGISTER_NAMES:
                    record[REGISTER_NAMES[address]] = value
                if alert:
                    record["status_alert"] = True
        record["verified"] = (record.get("id") == motor_id and record.get("model") == target["model"]
                              and set(REGISTER_NAMES.values()).issubset(record))
        if not record["verified"]:
            problems.append(f"ID {motor_id} identity or registers could not be verified")
            continue
        if rates - {target["baud"]} or baud != target["baud"]:
            problems.append(f"ID {motor_id} answered at an unexpected baud")
        if record["operating_mode"] != 1:
            problems.append(f"ID {motor_id} operating mode is {record['operating_mode']}; velocity mode is 1")
        if record["torque"] or record["hardware_error"] or record.get("status_alert"):
            problems.append(f"ID {motor_id} reported torque on or a fault")
        if record["temperature_c"] >= 60:
            problems.append(f"ID {motor_id} temperature reached the firmware cutoff")
    live["expected_inventory_verified"] = all(row["verified"] for row in live["addressed_checks"])
    return problems


def run(args, result, expected, history_path):
    port = args.port or os.environ.get("OPENCR_PORT") or find_port()
    result.update(adapter=port, device=os.path.realpath(port), stage="open_uart")
    progress(f"Opening {port}.")
    with control_connection(port, "startup-check", j3_baud=args.baud if args.wait_for_reset else None) as board:
        board.report = lambda message: None
        if args.wait_for_reset is not None:
            board.report = progress
            result["stage"] = "rom_sync"
            progress(f"Polling J3 at {args.baud} 8E1 for {args.wait_for_reset:g}s. "
                     "Ready for a BOOT-held reset.")
            probe = board.wait_for_rom(args.wait_for_reset)
        else:
            result["stage"] = "runtime_status"
            probe = board.probe_boot(probe_j3=args.j3, baud=args.baud)
        result["boot_mode"] = probe.mode
        result["flash_ready"] = probe.mode == "stm32_rom"
        if probe.status is not None:
            result["controller"] = {"status": probe.status.line}
        if args.j3:
            result["stage"] = "rom_sync" if probe.id_reply is None else "rom_get_id"
            result["j3"] = {"baud": args.baud, "format": "8E1",
                            "sync_rx_hex": [value.hex(" ") for value in probe.sync_replies],
                            "get_id_rx_hex": None if probe.id_reply is None else probe.id_reply.hex(" "),
                            "reply_bytes": probe.reply_bytes}
            if probe.sync_attempts is not None:
                result["j3"]["sync_attempts"] = probe.sync_attempts
            if probe.mode == "application":
                result["stage"] = "runtime_status"
                raise RuntimeError("The runtime application answered on this connection")
            if not result["flash_ready"]:
                if not any(probe.sync_replies):
                    raise RuntimeError("No bytes returned to ROM synchronization on J3")
                raise RuntimeError("The UART replied but did not return the complete STM32 ID 0x0449")
            return
        if probe.status is None:
            raise RuntimeError("No valid OpenCR runtime status in 2.2 seconds on the application UART")
        if probe.status.armed:
            raise RuntimeError("OpenCR is already armed")
        features, power = runtime_features(board)
        result["controller"].update(confirmed_features=features, power=power,
                                    motion_firmware="confirmed" if "track" in features else "unconfirmed")
        if not probe.status.stop_closed or probe.status.latched:
            result["stage"] = "stop_state"
            raise RuntimeError("OpenCR reports an open D8 or latched stop")
        if not args.motors:
            return
        result["stage"] = "motor_inventory"
        if not {"discovery", "inventory"} <= set(features):
            raise RuntimeError("Installed firmware did not acknowledge the discovery and inventory commands")
        problems = check_motors(board, expected, result)
        live = result["live_motors"]
        if live["expected_inventory_verified"]:
            record = {"observed_at": now_utc(), "source": port, "motors": live["addressed_checks"],
                      "broadcast_replies": live["broadcast_replies"]}
            try:
                save_history(history_path, record)
            except OSError as error:
                result["history_write_error"] = str(error)
        if "track" not in features:
            problems.append("Installed firmware did not acknowledge TRACK?")
        if problems:
            result["motion_blockers"] = problems
            raise RuntimeError("See the live inventory and motion blockers")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="override the OpenCR adapter path")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--j3", action="store_true", help="check the ROM chip ID on the programming header")
    modes.add_argument("--motors", action="store_true",
                       help="temporarily arm and power the motor bus for pings and register reads")
    parser.add_argument("--baud", type=int, choices=(38400, 115200), default=38400, help="J3 baud rate")
    parser.add_argument("--wait-for-reset", type=float, metavar="SECONDS",
                        help="with --j3, poll across a BOOT-held reset for the OpenCR chip ID")
    args = parser.parse_args()
    if args.wait_for_reset is not None:
        if not args.j3:
            parser.error("--wait-for-reset requires --j3")
        if not math.isfinite(args.wait_for_reset) or args.wait_for_reset <= 0:
            parser.error("--wait-for-reset requires a positive, finite number of seconds")
    history = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "skala/opencr-motors.json"
    baseline = json.loads(COMMISSIONED.read_text())
    result = {"checked_at": now_utc(), "check": "flash" if args.j3 else "motors" if args.motors else "runtime",
              "stage": "find_adapter", "boot_mode": "unknown", "flash_ready": False, "live_motors": None,
              "previous_complete_inventory": read_history(history, baseline)}
    try:
        run(args, result, baseline["motors"], history)
        result.update(outcome="pass", stage="complete")
    except (OSError, RuntimeError) as error:
        result.update(outcome="blocked", detail=str(error))
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result["outcome"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
