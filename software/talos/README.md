# talos (body layer) — archived opencr integration instructions

**Archived OpenCR integration instructions.** For the Pi 5 / OpenRB-150 / BNO085 / LM2596 build use [Current Pi telemetry](../../docs/assembly/telemetry-v2.md). The material below is retained for the hardware revision and test history it describes.

**Hardware change, 2026-12-08.** OpenRB is selected for the motors and the Adafruit BNO085 for inertial sensing. The existing serial client and IMU publisher target the former OpenCR. The `opencr_imu` frame and the saved bias/scale values belong to that board. [Controller and IMU decision](../../docs/assembly/hardware-v2.md)

Updated 2026-12-01.

Body driver and recorder work for the Raspberry Pi 5, using the retained Ubuntu Noble/ROS 2 Jazzy SD card. See the [Pi 5 migration audit](../../docs/assembly/pi5-migration-audit-2026-12-01.md). The [OpenCR USB client](opencr_usb.py) is the first driver component and talks directly to the [D7 bench firmware](../../firmware/opencr_reflex/README.md#d7-output-bench-check).

The commands below describe the historical USB bench setup. Current OpenCR firmware uses a separately powered UART connection through DTECH; its Pi device path and integration still need qualification. Do not connect the damaged OpenCR USB port. With relay and motors disconnected, the original bench commands were:

```sh
/usr/bin/python3 software/talos/opencr_usb.py status
/usr/bin/python3 software/talos/opencr_usb.py hold --seconds 2
```

Use the system Python with `python3-serial`. The client uses the ROBOTIS link under `/dev/serial/by-id/`; `--port` before the subcommand selects a specific device. `status` reads the board. `hold` requires an explicit duration, closed D8, and a clear latch. It sends keepalives while armed and requests disarm when finished. A Pi bench test confirmed that killing the client while armed left the board disarmed and latched when the client reopened USB. On this bench firmware, close D8 and press SW2 to acknowledge the stop before a new arm request.

The [S1 system plan](../../docs/assembly/s1-system-plan.md#software-and-data-endpoint) defines device qualification, local teleop, bounded capture queues, clock/gap handling, recording and fault behavior through the complete fixed-track platform. Implement against the [Talos capability contract](../../docs/design/talos-capability-manifest.md); publish only exercised hardware. Camera Module 3 Standard is the owned CAD baseline, but substitution is allowed after a mounting/power/driver review. Use the owned WM8960 stereo microphones and identified A1/interface. Stationary capture precedes mobile integration; Sophia/Cliste connection follows replayable local episodes.

The separate [workstation Docker environment](../../docs/assembly/ros2-workstation-docker.md) supplies Jazzy tools, RViz and rosbag2. The [Skala simulation](../../docs/simulation/skala-slam.md) adds the current CAD, Gazebo physics/sensors, LiDAR SLAM and local WASD/gamepad controls. Its GUI and local operation have been exercised; direct ROS communication between the container and Pi remains untested. It provides a place to develop against simulated data and later refine estimates from telemetry. It does not implement this Pi body layer or start physical device drivers.

### Local startup checks

Run these commands on the Pi from the Skala checkout. Each writes progress to stderr and a dated JSON report to stdout.

```sh
bash scripts/skala-robot-check                   # Runtime on D0/D1, motor power stays off on a disarmed board
bash scripts/skala-robot-check --motors          # Runtime on D0/D1, temporarily power the bus to read the motors
bash scripts/skala-robot-check --j3 --baud 115200 # Programming header, read the STM32 chip ID
bash scripts/skala-robot-check --j3 --wait-for-reset 60 # Poll at 38,400 baud while pressing BOOT and RESET
```

The runtime check identifies the adapter and waits for the application's status line. On a disarmed board it reads D8, the stop latch, board voltage, motor-rail state and firmware capabilities. The optional motor check requires closed D8 and a clear stop latch. It pings at 57,600 and 1,000,000 baud, then reads each commissioned XL430 directly, including when its broadcast reply was missed. It requests disarm after each bus operation. The check reports unexpected IDs, missing replies, position mode, torque state and hardware errors. Motor IDs identify devices on the shared bus. Track side and forward direction require observation on the chassis.

To reproduce the verified J3 handshake, start the check with `--wait-for-reset` and wait for its ready message. Hold BOOT, tap and release RESET, then release BOOT after two seconds. The Pi polls throughout the reset. Only a complete STM32F746 GET ID response sets `flash_ready`. An empty response leaves the boot mode unknown.

`live_motors: null` means this run did not query the motor bus. `previous_complete_inventory` holds the last complete addressed inventory or the dated commissioning record. A completed live inventory is saved atomically under `$XDG_STATE_HOME/skala` (default `~/.local/state/skala`).

The Pi's user service runs the runtime check once at startup. Its report is available with `journalctl --user -u skala-startup-check.service -b -o cat`. When the separately powered OpenCR starts later, rerun the check. The default service sends no arm, torque or velocity command.

### Local DualShock 4 track controls

The paired Bluetooth controller drives the two XL430s through the OpenRB-150 factory USB bridge. Start a session with `systemctl --user start skala-gamepad` and end it with `systemctl --user stop skala-gamepad`. The foreground equivalent is `bash scripts/skala-robot-telemetry --openrb-gamepad`. The launcher uses the commissioned board’s USB by-ID path and the Pi’s DYNAMIXEL SDK. Set `OPENRB_PORT` to select a replacement board. Stop the session before opening the motor bus for standalone diagnostics. For the older OpenCR setup, `OPENCR_PORT=/path/to/uart bash scripts/skala-robot-telemetry --gamepad` selects the original UART driver.

1. Let the **left analog stick** center and release L1. Hold L1 to arm, then move the stick forward/back to drive or sideways to turn. Deflection controls speed up to about 2 rpm per track. This particular controller reads as far as 38% right at rest. Its steering calibration treats raw readings from 44% right to 12% left as neutral, then scales steering progressively to each endpoint. Forward/back and other controllers retain their usual center range. For the four flat arrow buttons, run the foreground command with `--directions dpad`. Forward commands left ID 2 positive and right ID 1 negative.
2. Release L1 to disarm. Circle also disarms. After a stop or connection loss, release all directions and L1 before pressing again. The Pi requests torque-off on both motors and checks the readback. The factory bridge leaves motor power available. During the attended raised-track tests the bench supply output is the manual cutoff.
3. Use `journalctl --user -fu skala-gamepad` for arm/disarm messages. Foxglove can show motor state in `/diagnostics` and signed encoder positions and speeds in `/skala/drive/joint_states`. Only the local controller issues drive commands in this mode.

For a new Pi installation, pair the DualShock 4 over Bluetooth, run `sudo scripts/install-skala-gamepad-rule` once, and link the supplied user unit with `systemctl --user link "$PWD/config/robot/skala-gamepad.service"`. The rule permits reading the controller's continuously advancing report timestamps, including while the stick is steady. A report gap over 200 ms disarms local drive.

### Pi and OpenCR telemetry

Run `bash scripts/skala-robot-telemetry` from the repository root on the Pi. It uses the bench Pi 5 OpenCR adapter's physical USB path. Set `OPENCR_PORT` if the adapter moves to another port.

| ROS topic | Foxglove view | Data |
| --- | --- | --- |
| `/diagnostics` | Diagnostics | Pi load, memory, root disk space and uptime. OpenCR arm mode, SW1/SW2, D8, D7, stop latch and IMU status |
| `/pi/cpu_temperature` | Plot `.temperature` | CPU temperature in °C |
| `/pi/wifi_signal_dbm` | Plot `.data` | Wi-Fi received signal strength in dBm when available |
| `/opencr/imu/accel_raw` | Plot `.vector.x`, `.vector.y`, `.vector.z` | Accelerometer counts |
| `/opencr/imu/gyro_raw` | Plot `.vector.x`, `.vector.y`, `.vector.z` | Gyroscope counts |
| `/opencr/imu/accel_mps2` | Plot `.vector.x`, `.vector.y`, `.vector.z` | Per-axis corrected acceleration in m/s² |
| `/opencr/imu/gyro_bias_corrected_counts` | Plot `.vector.x`, `.vector.y`, `.vector.z` | Gyroscope counts with stationary bias removed |
| `/opencr/imu/data_raw` | Plot `.angular_velocity.x`, `.angular_velocity.y`, `.angular_velocity.z` | Calibrated angular velocity in rad/s and accelerometer specific force in m/s² |
| `/opencr/imu/linear_accel_mps2` | Plot `.vector.x`, `.vector.y`, `.vector.z` | Estimated gravity-compensated acceleration in the IMU frame |

The OpenCR publisher reads bench status and requests IMU samples while the board reports disarmed. IMU values are raw sensor counts with Pi reception timestamps. The publisher holds the UART exclusively. Stop it before opening the port for motor commissioning, then restart it when finished.

The corrected topics require the board-specific coefficients in `~/.config/skala/imu-calibration.json` on the Pi. Restart the launcher after updating the file. The standard IMU and gravity-compensated topics also require the gyro scale. The standard IMU message marks orientation unavailable. Gravity compensation estimates tilt from gyro and accelerometer readings, so sustained acceleration can affect the estimate.

The [robot connection guide](../../docs/assembly/robot-connection.md) supplies a native Pi environment, Foxglove viewing profile and optional bridge service under `config/robot/`, with launcher `scripts/skala-robot-bridge`. Windows reaches the bridge through SSH. These are telemetry connection tools; they do not implement this directory's hardware driver or controller requirements.

The [audio memory handoff](../../docs/research/2026-10-25-audio-memory-handoff.md)
records future capture-clock, gap, buffering and restart requirements drawn from
Cliste's experiments. Reuse the maintained Cliste encoder/memory and the
device-independent LOGOS Talos interfaces when that integration is undertaken.
