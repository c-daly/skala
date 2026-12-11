# Skala commissioning v2

Updated 2026-12-09. Use this procedure on the Pi 5, OpenRB-150, Adafruit 4754 BNO085 and LM2596 two-servo supply. Use the [v2 wiring plan](hardware-v2.md) at the bench and the [v2 assembly guide](assembly-v2.md) for physical checks. The initial Pi 5 audit established a Noble/Jazzy boot with peripherals detached. New board fit, real IMU data, loaded regulator behavior and motion remain separate results. [Pi 5 audit](pi5-migration-audit-2026-12-01.md)

Record each run with date, gate, hardware revisions, actual wiring and supply, firmware/driver identities, commands, expected result, measured result and file locations. Mark **pass**, **fail**, **partial** or **blocked**. Record voltages at the point of use and retain traces for transient tests. No physical gate is marked passed by this document.

| Gate | Energized equipment | Evidence to retain |
| --- | --- | --- |
| G0 inventory | Pi; OpenRB on USB only for identification | Backup, OS/ROS, device hotplug identity, unpowered mechanical fits |
| G1 sensors | Pi and secured sensors; battery, tracks and head servos disconnected | Audio, camera, scan and BNO085 captures separately and together |
| G2 power and cutoff | Current-limited supply with output switch and dummy loads | 5.0 V servo rail under load, track and servo supplies off with Pi USB attached |
| G3 first motion | Bench-qualified branches, tracks raised, one actuator at a time | ID/side/direction, servo endpoints, loaded 5 V behavior |
| G4 fault tests | Tracks raised, actuator switch within reach | Stop on command loss and stationary restart until a fresh command |
| G5 floor checkout | Qualified battery/harness, low speed, level clear floor | Drive/turn/stop, loaded power, thermal, track and cable checks |
| G6 moving capture | Fully qualified installed system | Replayable synchronized observations, actions, timestamps and fault state |

## G0 — identify the actual build

1. Disconnect the replacement XT60 pack, external drive input, both XL430 leads and the head supply. With USB removed, inspect the OpenRB screw fit independently of the printed posts, secure or separately support each board, record jumper positions and photograph the BNO085 orientation. Compare the actual LM2596 outline and mounting holes to the trial plate before installing it; verify the two chassis fixings and underside nut clearance. Label the pan and tilt servo plugs by function after checking their actual pin order. On the rear-exit P13, check that the pan cable clears both flange screws and reaches its mating plug with slack over the rear saddle. Seat the deck, hand-sweep the head and check the tilt lead and ribbon throughout the sweep.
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

**G2b, switch off both branches.** Leave the motors and servos unplugged. Record the OpenRB jumper position and the intended USB connection. Put dummy loads on DXL VDD/GND and the LM2596 output. Keep the Pi on its separate supply.

1. Use the current-limited bench supply at 11.1 V and check the powered readings at both loads. With the Pi USB cable attached, turn the supply output off. Confirm both loaded rails fall to approximately 0 V after the converter discharges and the Pi stays up. If DXL remains powered, disconnect the supplies and correct the jumper or USB power path before connecting actuators.
2. For battery operation repeat the same check with the reachable on/off switch in the fused common feed. First resolve the 12.6 V full-pack voltage against the XL430’s 12.0 V maximum. Initial raised-track tests may use the bench supply.

**G2c, both camera-servo connectors with servos unplugged.** With power off, check continuity from E06 OUT+ to the supply pin of each labelled plug, from E06 OUT− to both return pins and OpenRB GND, and from the proposed D5/D6 outputs to only their respective signal pins. Check that supply, return and signal are not shorted together and that E06 OUT+ does not reach an OpenRB I/O, 5 V pin or DYNAMIXEL connector. With the current-limited supply on, measure **+5.0 V at each empty plug relative to its own return**, then repeat with an appropriate dummy load at each plug and both together. Record voltage at each plug, input/output current and connector polarity. Switch actuator power off while OpenRB remains on USB and verify both plugs fall to approximately 0 V after discharge. Do not connect a servo until these checks pass. [W13–W15 pin schedule](hardware-v2.md#power-and-signal-connections)

## G3 — identify and move one actuator at a time

Secure the chassis with tracks clear. With power off, unplug the unused actuator for each test. With power off attach only one XL430 to a verified DYNAMIXEL TTL path. Record ID, baud, protocol, operating mode, startup torque behavior, alerts, voltage and temperature for each side. On a direct SDK-compatible TTL adapter, run the read-only inventory from the repository root using its verified path, the expected motor ID and the configured baud:

```sh
python3 software/talos/dynamixel_inventory.py --port "$TTL_ADAPTER" --id "$MOTOR_ID" --baud "$MOTOR_BAUD"
```

The inventory tool pings and reads the motor. Installing a different bridge sketch changes the OpenRB firmware under test. Restore the intended firmware and recheck G2 before motion.

On verified motion firmware, start at zero command, enable one raised track, request a small bounded movement and stop. Record physical direction, reported velocity/position, current or load telemetry actually available, command expiry and the response to switching off actuator power. Repeat on the other side.

### G3 camera head — pan and tilt servos

Use the [W13–W15 connector schedule](hardware-v2.md#power-and-signal-connections) and the completed G2 checks. Keep the tracks raised and disconnected, use the current-limited 11.1 V bench supply for E06, and keep its output switch within reach. Confirm which firmware is on OpenRB and how it commands D5/D6; a generic `analogWrite` duty cycle is not a 50 Hz position-servo pulse. The [OpenRB pin list](https://emanual.robotis.com/docs/en/parts/controller/openrb-150/) marks D5/D6 PWM-capable, but the I/O level is 3.3 V. The [MG90S reference pulse diagram](https://components101.com/sites/default/files/component_datasheet/MG90S-Datasheet.pdf#page=2) uses a roughly 20 ms frame with 1.5 ms as nominal center. Verify the actual servo accepts the 3.3 V signal; do not assume the published 4.8–6 V power range proves that. A temporary bench sketch or PWM source has its own recorded identity; uploading it replaces the firmware being tested and does not qualify the final motion firmware.

1. With **both servo plugs disconnected**, command a neutral 1500 µs pulse on one output at a time. Use a scope or logic analyzer at the connector signal pin relative to its return to record pulse width, period and high level. Confirm D5 reaches only the labelled pan plug and D6 only the tilt plug. Check both outputs at once, including for timer conflicts or jitter. If no verified 50 Hz pulse train is available, leave this gate blocked.
2. With power off, remove each servo horn from its spline or otherwise release its load while keeping the servo body secured. Connect **pan only** to its checked plug; keep tilt unplugged. Apply power and command the neutral pulse. Record startup movement, 5 V at the pan plug, supply current and whether the 3.3 V signal is recognized. Turn power off before moving the connector. Repeat for **tilt only**. Stop if a servo chatters, stalls, heats, does not respond reliably or pulls the rail down. A 5 V logic buffer is an alternate interface to qualify if 3.3 V control fails; never drive 5 V back into an OpenRB I/O pin.
3. For each unloaded servo, command a **small pulse change** around measured neutral, for example 1500 → 1450 → 1500 → 1550 → 1500 µs, one servo at a time. Observe direction and repeatability without using 1000/2000 µs as automatic endpoints. Record the pulse widths and physical direction. With power off, refit the pan horn with the yoke forward and the tilt horn with the camera level at the measured neutral positions; confirm spline and centre-screw retention.
4. With the head assembled and power off, hand-sweep the mechanism to find free motion and cable limits. Power one servo at a time, advance its pulse width in small steps only within the free range, and record the first safe pulse limits in each direction for pan and tilt. Stop before printed contact, ribbon tension, lead pull, servo buzz or a current rise indicating a stall. Command neutral and verify the head returns without binding.
5. Connect **both** servos with power off. Recheck connector labels and common ground, then command neutral on both before enabling E06. Move pan and tilt separately and together within their recorded limits. Measure 5 V at **both plugs** during simultaneous starts and reversals, input current, regulator temperature, output jitter and camera/lead clearance over the combined sweep. Repeat with the deck seated. Retain the actual D5/D6 map, pulse limits, observed angles, voltage and current traces, temperature and any resets or failed poses.
6. Test command loss and OpenRB reset with the head free and the switch reachable. Record whether either servo moves on reset or stale commands; require a defined neutral or disabled startup behavior in the final firmware before mobile use. Switch actuator power off and verify both servos de-energize while the Pi remains up. Restore and identify the intended motion firmware after any temporary bench sketch, then repeat the signal and startup checks on that firmware.

## G4 — faults on the raised robot

With both tracks raised and power within reach, start from zero, request a slow movement, then stop sending commands. Verify the tracks stop. Repeat with a host disconnect and an OpenRB reset. Clear pending commands and cycle actuator power. Verify the tracks stay still until a fresh motion command, and record any head movement on power-up. Confirm the installed switch stops both branches before floor use.

## G5 — first floor run

Use the qualified battery configuration and a reachable actuator-power switch on a level, clear floor. Begin with short low-speed straight segments, then turns and stops. Check track direction/slip, fastener witness marks, cable clearance, battery and servo voltage, temperature and Pi throttle flags. Inspect the idler caps, axles, tracks and head before increasing duration or load.

## G6 — moving camera, LiDAR and IMU capture

Record synchronized or time-correlated camera frames, scans, stereo audio, BNO085 reports, commands, wheel feedback and power/fault state through a straight segment, turn and stop. Document timestamp origins, clock offsets, frames, gaps and calibration. Replay on another host and match observed turns and stops to commands and IMU/scan data. Retain failed or partial episodes with their limits. Simulation and stationary recordings do not qualify this gate.
