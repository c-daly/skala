"""Read a single detached XL430 through a DYNAMIXEL TTL USB adapter."""

import argparse
import json
import sys

from dynamixel_sdk import COMM_SUCCESS, PacketHandler, PortHandler


XL430_MODEL = 1060
STATUS_ALERT = 0x80
REGISTERS = (
    ("firmware_version", 6, 1),
    ("id", 7, 1),
    ("baud_rate_code", 8, 1),
    ("drive_mode", 10, 1),
    ("operating_mode", 11, 1),
    ("protocol_type", 13, 1),
    ("temperature_limit_c", 31, 1),
    ("max_voltage_limit_decivolts", 32, 2),
    ("min_voltage_limit_decivolts", 34, 2),
    ("torque_enable", 64, 1),
    ("hardware_error_status", 70, 1),
    ("bus_watchdog_20ms", 98, 1),
    ("present_position_counts", 132, 4),
    ("present_voltage_decivolts", 144, 2),
    ("present_temperature_c", 146, 1),
)


def check_response(packet, name, result, error):
    if result != COMM_SUCCESS:
        raise RuntimeError(f"{name}: {packet.getTxRxResult(result)}")
    if error & ~STATUS_ALERT:
        raise RuntimeError(f"{name}: {packet.getRxPacketError(error & ~STATUS_ALERT)}")
    return bool(error & STATUS_ALERT)


def read_motor(port, packet, motor_id):
    model, result, error = packet.ping(port, motor_id)
    alert = check_response(packet, "ping", result, error)
    if model != XL430_MODEL:
        raise RuntimeError(f"Expected XL430 model {XL430_MODEL}; device {motor_id} returned {model}")

    inventory = {"model_number": model}
    readers = {1: packet.read1ByteTxRx, 2: packet.read2ByteTxRx, 4: packet.read4ByteTxRx}
    for name, address, width in REGISTERS:
        value, result, error = readers[width](port, motor_id, address)
        alert |= check_response(packet, name, result, error)
        inventory[name] = value
    # The watchdog register uses signed storage. -1 is its error state.
    if inventory["bus_watchdog_20ms"] == 255:
        inventory["bus_watchdog_20ms"] = -1
    if inventory["present_position_counts"] >= 2**31:
        inventory["present_position_counts"] -= 2**32
    if inventory["firmware_version"] >= 45:
        startup, result, error = packet.read1ByteTxRx(port, motor_id, 60)
        alert |= check_response(packet, "startup_configuration", result, error)
        inventory["startup_configuration"] = startup
        inventory["startup_torque_on"] = bool(startup & 0x01)
        inventory["startup_ram_restore"] = bool(startup & 0x02)
        inventory["torque_on_goal_update"] = bool(inventory["drive_mode"] & 0x08)
    inventory["status_alert"] = alert
    return inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Direct TTL adapter device path")
    parser.add_argument("--id", required=True, type=int, help="Expected unicast motor ID")
    parser.add_argument("--baud", type=int, default=1_000_000)
    args = parser.parse_args()
    if not 0 <= args.id <= 252:
        parser.error("--id must be a unicast ID from 0 to 252")

    port = PortHandler(args.port)
    try:
        if not port.setBaudRate(args.baud):
            raise RuntimeError(f"Could not open {args.port} at {args.baud} baud")
        inventory = read_motor(port, PacketHandler(2.0), args.id)
        print(json.dumps({"port": args.port, "query_baud": args.baud, **inventory}, indent=2))
    except (OSError, RuntimeError) as error:
        print(f"XL430 inventory: {error}", file=sys.stderr)
        return 1
    finally:
        if port.is_open:
            port.closePort()
    return 0


if __name__ == "__main__":
    sys.exit(main())
