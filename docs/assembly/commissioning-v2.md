# Skala commissioning v2

Updated 2026-12-09. Use this procedure on the Pi 5, OpenRB-150, Adafruit 4754 BNO085 and LM2596 two-servo supply. Use the [v2 wiring plan](hardware-v2.md) at the bench and the [v2 assembly guide](assembly-v2.md) for physical checks. The initial Pi 5 audit established a Noble/Jazzy boot with peripherals detached. New board fit, real IMU data, loaded regulator behavior and motion remain separate results. [Pi 5 audit](pi5-migration-audit-2026-12-01.md)

Record each run with date, gate, hardware revisions, actual wiring and supply, firmware/driver identities, commands, expected result, measured result and file locations. Mark **pass**, **fail**, **partial** or **blocked**. Record voltages at the point of use and retain traces for transient tests. No physical gate is marked passed by this document.

| Gate | Energized equipment | Evidence to retain |
| --- | --- | --- |
| G0 inventory | Pi; OpenRB on USB only for identification | Backup, OS/ROS, device hotplug identity, unpowered mechanical fits |
| G1 sensors | Pi and secured sensors; battery, tracks and head servos disconnected | Audio, camera, scan and BNO085 captures separately and together |
| G2 power and stop | Current-limited bench source, dummy loads, actual controller for fault tests | LM2596 regulation, loaded DXL and servo rail cutoff, USB interaction, explicit rearm |
| G3 first motion | Bench-qualified branches, tracks raised, one actuator at a time | ID/side/direction, servo endpoints, loaded 5 V behavior |
| G4 fault tests | Both tracks clear, independent stop accessible | Fault traces, command timeout and rearm behavior on installed wiring |
| G5 floor checkout | Qualified battery/harness, low speed, level clear floor | Drive/turn/stop, loaded power, thermal, track and cable checks |
| G6 moving capture | Fully qualified installed system | Replayable synchronized observations, actions, timestamps and fault state |

## G0 — identify the actual build

1. Disconnect LB-012, external drive input, both XL430 leads and the head supply. With USB removed, inspect the OpenRB screw fit independently of the printed posts, secure or separately support each board, record jumper positions and photograph the BNO085 orientation. Check P13's forward wire exit and the flexible leads with power off.
2. Preserve the existing Pi installation. Save configuration and a recoverable SD image before changing the system. For an offline image shut down, remove the card, identify its **source** by model/size and store the copy on a different device. Retain its checksum and verify readability. Record actual versions on the Pi:

```sh
tr -d '\0' </proc/device-tree/model
cat /etc/os-release
uname -r
ls /opt/ros
lsusb
lsblk -o NAME,SIZE,MODEL,MOUNTPOINTS
```

3. Photograph the OpenRB jumper and with power removed select the vendor's USB-only logic configuration. Leave DXL sockets empty and VIN disconnected. On the Pi run `lsusb` and `ls -l /dev/serial/by-id /dev/serial/by-path` before insertion, after insertion of the OpenRB USB-C data cable, and after removal. Record the device that appears and disappears, including its physical port. A serial name or a factory default alone does not identify the installed sketch. Check any existing poller is stopped before sharing a port. [OpenRB power and USB setup](https://emanual.robotis.com/docs/en/parts/controller/openrb-150/)
4. Record the BNO085 board marking, bus choice, QT cable and sensor axes, and the LM2596 markings, polarity, trim or fixed output, component/input ratings, dimensions and terminals. The OpenRB board hardware remains unresolved until a fastener passes freely and retains the board. A secure temporary bench support permits isolated identification. Keep the installed-fit result open until it is demonstrated.

## G1 — stationary sensors on the Pi 5

Use the matching Pi supply. Secure the sensors, seat cables with power removed and leave actuator supplies disconnected. From the repository root, source `config/robot/ros-env.bash` in each ROS shell. Record `vcgencmd get_throttled` if available, kernel messages and Pi temperature before and after tests.

- **WM8960 audio.** Check HAT seating and existing overlay against the Pi 5 audit. Run `arecord -l`, then select its actual ALSA device, for example `arecord -D hw:CARD=wm8960soundcard,DEV=0 -f S32_LE -r 16000 -c 2 -d 10 g1-audio.wav`. Speak and tap by each microphone in turn. Replay the file and check both channels, duration and left/right response.
- **Camera Module 3.** Check the narrow Pi 5 cable end and CAM/DISP selection. Use the repository's model-aware `scripts/skala-camera` on the Pi. In another ROS shell use `ros2 topic list -t` and `ros2 topic hz /camera/image_raw` with the observed image topic. Record at least ten seconds with `ros2 bag record -o g1-camera /camera/image_raw` (substitute the observed topic); stop recording, replay and inspect real, focused frames.
- **RPLIDAR A1.** Secure the scanner and bare interface PCB. Confirm the power arrangement from the exact interface markings. Identify the serial device by USB insertion/removal with the OpenRB disconnected. For an identified A1 on the installed Jazzy driver, run `ros2 launch sllidar_ros2 sllidar_a1_launch.py serial_port:=/dev/VERIFIED_PORT` at the A1's 115200 baud. Check `ros2 topic hz /scan` and place a target at a known bearing and distance. Save the scan, observed rate, device identity and startup power result.
- **BNO085.** Use the isolated test below first. Repeat the axis checks after mounting. Qualify the selected installed bus with WM8960 active if sharing I²C1.

### BNO085 reports and body axes

Use the [v2 IMU wiring](hardware-v2.md#power-and-signal-connections). For the initial Pi I²C test enable the installed bus, check default mode/address on the board and use a Pi Python environment with Blinka and `adafruit-circuitpython-bno08x`. Adafruit documents Pi wiring and timing considerations. Record mode straps, bus speed and driver version. Repeated gaps or resets require a bus/pull-up/driver investigation or qualification of an alternate transport. [Adafruit Pi example](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/python-circuitpython)

Set a unique output path such as `export IMU_LOG=g1-bno085-upright.csv` before running. For the combined ten-minute run set `export CAPTURE_SECONDS=600`. These timestamps are host read times.

```bash
python3 - <<'PY' > "$IMU_LOG"
import os
import csv
import sys
import time
import board
from adafruit_bno08x import BNO_REPORT_ACCELEROMETER, BNO_REPORT_GYROSCOPE, BNO_REPORT_ROTATION_VECTOR
from adafruit_bno08x.i2c import BNO08X_I2C

imu = BNO08X_I2C(board.I2C())
for report in (BNO_REPORT_ACCELEROMETER, BNO_REPORT_GYROSCOPE, BNO_REPORT_ROTATION_VECTOR):
    imu.enable_feature(report)
writer = csv.writer(sys.stdout)
writer.writerow("host_monotonic_ns ax_mps2 ay_mps2 az_mps2 gx_rad_s gy_rad_s gz_rad_s qi qj qk qreal".split())
end = time.monotonic() + int(os.environ.get('CAPTURE_SECONDS', '30'))
while time.monotonic() < end:
    writer.writerow((time.monotonic_ns(), *imu.acceleration, *imu.gyro, *imu.quaternion))
    time.sleep(0.05)
PY
```

With +X forward, +Y left and +Z up, place each axis upward then downward on an indexed fixture. Check the mapped acceleration is about +g then −g along that axis and stationary gyro is near zero. From a marked start make a positive quarter-turn about each axis; check gyro sign and relative quaternion angle against fixture tolerance. Record quaternion order, units, mounting transform and sign corrections. Repeat upright and turn after power cycling. Pass with fresh, timestamped reports through each pose and after restart. Magnetic heading under actuator load needs its own observation.

### Combined capture and telemetry

Run camera, audio and LiDAR with `bash scripts/test_stationary_sensors.sh` from the repo root after starting the scan publisher. Set `AUDIO_DEVICE` to the verified ALSA input. If the camera is already publishing, set `CAMERA_TOPIC` to its observed image topic. Otherwise leave `CAMERA_TOPIC` unset and install `scripts/skala-camera` as `~/.local/bin/skala-camera` so the recorder can start it. The script records scan-rate diagnostics. To retain scan ranges as well, run `ros2 bag record -o g1-scan /scan` over the same interval. Capture BNO085 CSV over the same interval. Retain both outputs, overlaps, gaps/resets, voltage/thermal warnings and playback results. For remote viewing use the [v2 telemetry instructions](telemetry-v2.md). The Pi bridge and three-sensor script can run before a BNO085 ROS publisher exists; record an integrated ROS IMU test as pending until the consumer demonstrably receives fresh samples in the correct frame.

## G2 — verify regulator and independent cutoff

**G2a, isolated converter.** Disconnect the OpenRB, servos and motors from the test output. Identify IN+/IN− and OUT+/OUT−. Confirm the module components cover 12.6 V pack maximum. With the bench supply off wire its current-limited output to the converter input. Apply 11.1 V; set an adjustable unit to **5.0 V** across OUT+/OUT− with a meter. If a fixed unit gives another voltage, set it aside for this branch. Switch off before attaching an electronic or suitably rated resistive dummy load. Ramp to the **2 A combined planning allowance** at 5 V (10 W output). Log input voltage/current, voltage at the load, time, module temperature, droop and recovery on load steps. An unstable or thermally limiting module stays out of the robot. This check does not establish the servos' peak demand.

**G2b, two-branch stop.** Leave the actuators unplugged. Use dummy loads on both the DXL VDD/GND breakout and the regulated servo rail. Before energizing, record the reviewed K1 coil/enable circuit, button contacts, OpenRB power-source jumper and pin map, fuse ratings, common return, firmware identity and approved fault thresholds. A missing mapping or motion/stop firmware blocks controlled motion. The independent relay contact test and isolated regulator test can still be recorded separately.

1. With a fused current-limited source, verify the latching physical stop interrupts the K1 coil even while enable is asserted. Test USB-only, drive-only and combined-source states, powering off between wiring changes. Measure K1 input/output, DXL VDD and LM2596 output under load. Check host-side USB VBUS for backfeed with an appropriate breakout before connecting a host. Stop must remove power to both actuator branches with the Pi still up.
2. On the intended OpenRB firmware, scope boot/reset and disarmed output for transient enable. Explicitly arm the bench circuit, then exercise physical stop, stale commands with unrelated traffic still present, host disconnect and controller reset. Record command age, rail decay on both outputs, controller state and time to stop. Releasing the button or reconnecting must require acknowledgment and a fresh arm.
3. Qualify the actual jumper, supply and firmware combination used for motion. A passing unloaded LED test or an 11.1 V bench run does not qualify USB backfeed or the 12.6 V pack at the XL430. Verify voltage at the motor is within its documented range before approving B1.

## G3 — identify and move one actuator at a time

Secure the chassis with tracks clear. Keep E06 and track power independently disconnectable. With power off attach only one XL430 to a verified DYNAMIXEL TTL path. Record ID, baud, protocol, operating mode, startup torque behavior, alerts, voltage and temperature for each side. On a direct SDK-compatible TTL adapter, run the read-only inventory from the repository root using its verified path, the expected motor ID and the configured baud:

```sh
python3 software/talos/dynamixel_inventory.py --port "$TTL_ADAPTER" --id "$MOTOR_ID" --baud "$MOTOR_BAUD"
```

The inventory tool pings and reads the motor. Installing a different bridge sketch changes the OpenRB firmware under test. Restore the intended firmware and recheck G2 before motion.

On verified motion firmware, start at zero command, enable one raised track, request a small bounded movement and stop. Record physical direction, reported velocity/position, current or load telemetry actually available, command expiry and physical stop. Repeat on the other side. Measure servo signals with the servos disconnected. Confirm candidate D5/D6 and 3.3 V input compatibility. With horn/load released as appropriate, start each servo near center on the verified 5 V branch, check direction and set endpoints inside free mechanical travel. Fit at center, check cable sweep and measure voltage/current during simultaneous starts and reversals and temperature over sustained operation. Stop on binding, resets or unstable rail. Retain measured limits and the actual pin map.

## G4 — faults on the raised robot

Repeat stop, stale-command, USB loss, controller reset and host restart with both tracks raised and the head connected. Record the actual movements, both rail traces, time to stop and absence of automatic rearm. Test BNO085 data freshness independently of motion commands. Any unexpected motion or actuator supply remaining energized blocks the floor test.

## G5 — first floor run

Use the qualified power configuration and an accessible physical stop on a level, clear floor. Begin with short low-speed straight segments, then turns and deliberate stops. Record track direction/slip, witness-mark movement, retention, cable clearance, battery and servo voltage, temperature and Pi throttle flags. Inspect the idler caps, axles, tracks and head before increasing duration or load.

## G6 — moving camera, LiDAR and IMU capture

Record synchronized or time-correlated camera frames, scans, stereo audio, BNO085 reports, commands, wheel feedback and power/fault state through a straight segment, turn and stop. Document timestamp origins, clock offsets, frames, gaps and calibration. Replay on another host and match observed turns and stops to commands and IMU/scan data. Retain failed or partial episodes with their limits. Simulation and stationary recordings do not qualify this gate.
