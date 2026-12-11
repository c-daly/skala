# Skala workshop handoff v2

Updated 2026-12-11. The working set is the Pi 5 with the retained Noble/Jazzy installation, the OpenRB-150 for the XL430 tracks, the Adafruit BNO085 for body motion, and a confirmed PCA9685 for the camera servos. The owned 5 V/3 A USB-C bank is not yet qualified for Pi plus servo load. The track mechanism has moved by hand. Powered v2 motion and integrated sensor capture still await commissioning.

1. Check the bare OpenRB corner holes and retaining hardware. The available M2 screw stopped at the PCB. Mount the IMU with its forward reference recorded and check cable reach. [Assembly v2](docs/assembly/assembly-v2.md#mount-the-openrb-150)
2. Inventory USB with motors and drive power disconnected. Capture raw BNO085 reports and verify axes on the Pi 5. [Commissioning v2](docs/assembly/commissioning-v2.md)
3. Connect the PCA9685 to Pi I²C, 3.3 V logic and ground; qualify a 5 V feed to V+ and the combined Pi plus servo load. Check both servo plugs and V+ cutoff. Resolve full-pack drive voltage before battery operation. [Servo controller assembly](docs/assembly/assembly-v2.md#111-connect-the-camera-servo-controller)
4. Retain the Pi 5 audit and USB network fallback until the onboard route is proven. [Pi migration audit](docs/assembly/pi5-migration-audit-2026-12-01.md) · [Telemetry v2](docs/assembly/telemetry-v2.md)

The earlier UART recovery, firmware images and bench records are in the [deprecated v1 handoff](HANDOFF-v1.md).
