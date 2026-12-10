# Skala workshop handoff v2

Updated 2026-12-09. The working set is the Pi 5 with the retained Noble/Jazzy installation, the OpenRB-150 for the XL430 tracks and servo signals, the Adafruit BNO085 for body motion, and an owned LM2596 module for the camera servos. The track mechanism has moved by hand. Powered v2 motion and integrated sensor capture still await commissioning.

1. Check the bare OpenRB corner holes and retaining hardware. The available M2 screw stopped at the PCB. Mount the IMU with its forward reference recorded and check cable reach. [Assembly v2](docs/assembly/assembly-v2.md#mount-the-openrb-150)
2. Inventory USB with motors and drive power disconnected. Capture raw BNO085 reports and verify axes on the Pi 5. [Commissioning v2](docs/assembly/commissioning-v2.md)
3. Bench-check the owned LM2596 at 5.0 V and under load. Resolve the hardware cutoff, approved OpenRB firmware, USB interaction, fully charged battery voltage and tray clearance before motion. [Hardware and wiring v2](docs/assembly/hardware-v2.md)
4. Retain the Pi 5 audit and USB network fallback until the onboard route is proven. [Pi migration audit](docs/assembly/pi5-migration-audit-2026-12-01.md) · [Telemetry v2](docs/assembly/telemetry-v2.md)

The earlier UART recovery, firmware images and bench records are in the [deprecated v1 handoff](HANDOFF-v1.md).
