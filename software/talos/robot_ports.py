"""Resolve the Pi's OpenCR and RPLIDAR serial links across the two adapter setups."""

import argparse
from pathlib import Path

from serial.tools import list_ports


BY_ID = Path("/dev/serial/by-id")
DTECH = BY_ID / "usb-Prolific_Technology_Inc._USB-Serial_Controller_CXALm153609-if00-port0"
LIDAR = BY_ID / "usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"
LEGACY = {
    "opencr": Path("/dev/serial/by-path/platform-xhci-hcd.1-usb-0:2:1.0-port0"),
    "lidar": Path("/dev/serial/by-path/platform-xhci-hcd.0-usb-0:2:1.0-port0"),
}


def device_port(device):
    native = list(BY_ID.glob("usb-ROBOTIS_OpenCR*"))
    if device == "opencr":
        if len(native) == 1:
            return str(native[0])
        if len(native) > 1:
            raise RuntimeError("Multiple OpenCR boards present. Specify the port.")
        if DTECH.exists():
            return str(DTECH)
    cp2102 = {Path(p.device) for p in list_ports.comports()
              if (p.vid, p.pid, p.serial_number) == (0x10c4, 0xea60, "0001")}
    legacy = LEGACY[device]
    if len(cp2102) > 1 and legacy.resolve() in cp2102:
        return str(legacy)
    if device == "lidar" and cp2102 == {LIDAR.resolve()}:
        if DTECH.exists() or native or LIDAR.resolve() != LEGACY["opencr"].resolve():
            return str(LIDAR)
    raise RuntimeError(f"Cannot identify the {device} port. Specify {device.upper()}_PORT.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", choices=LEGACY)
    try:
        print(device_port(parser.parse_args().device))
    except RuntimeError as error:
        parser.exit(1, f"{error}\n")
