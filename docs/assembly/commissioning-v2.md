# Skala commissioning v2

Updated 2026-12-11. Use this procedure on the Pi 5, OpenRB-150, Adafruit 4754 BNO085 and PCA9685 camera servo controller. Use the [v2 wiring plan](hardware-v2.md) at the bench and the [v2 assembly guide](assembly-v2.md) for physical checks. The initial Pi 5 audit established a Noble/Jazzy boot with peripherals detached. New board fit, real IMU data, loaded 5 V source behavior and motion remain separate results. [Pi 5 audit](pi5-migration-audit-2026-12-01.md)

Record each run with date, gate, hardware revisions, actual wiring and supply, firmware/driver identities, commands, expected result, measured result and file locations. Mark **pass**, **fail**, **partial** or **blocked**. Record voltages at the point of use and retain traces for transient tests. No physical gate is marked passed by this document.

| Gate | Energized equipment | Evidence to retain |
| --- | --- | --- |
| G0 inventory | Pi; OpenRB on USB only for identification | Backup, OS/ROS, device hotplug identity, unpowered mechanical fits |
| G1 sensors | Pi and secured sensors; battery, tracks and head servos disconnected | Audio, camera, scan and BNO085 captures separately and together |
| G2 power and cutoff | Current-limited supply with output switch and dummy loads | 5 V servo rail under load; independent drive and servo cutoffs with the Pi running |
| G3 first motion | Bench-qualified branches, tracks raised, one actuator at a time | ID/side/direction, servo endpoints, loaded 5 V behavior |
| G4 fault tests | Tracks raised, actuator switch within reach | Stop on command loss and stationary restart until a fresh command |
| G5 floor checkout | Qualified battery/harness, low speed, level clear floor | Drive/turn/stop, loaded power, thermal, track and cable checks |
| G6 moving capture | Fully qualified installed system | Replayable synchronized observations, actions, timestamps and fault state |

## G0 — identify the actual build

1. Disconnect the replacement XT60 pack, external drive input, both XL430 leads and the head supply. With USB removed, inspect the OpenRB screw fit independently of the printed posts, secure or separately support each board, record jumper positions and photograph the BNO085 orientation. Measure the PCA9685 board and verify its insulated mounting, output connector clearance and access. Label the pan and tilt servo plugs by function after checking their actual pin order. On the rear-exit P13, check that the pan cable clears both flange screws and reaches its mating plug with slack over the rear saddle. Seat the deck, hand-sweep the head and check the tilt lead and ribbon throughout the sweep.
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
4. Record the BNO085 board marking, bus choice, QT cable and sensor axes, and the PCA9685 board markings, dimensions, VCC/V+ separation and output-pin orientation. Record the 5 V bank model, USB-C output rating, Pi 5 V header access, servo cutoff and wire/connector ratings. The OpenRB board hardware remains unresolved until a fastener passes freely and retains the board. A secure temporary bench support permits isolated identification. Keep the installed-fit result open until it is demonstrated.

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

## G2 — verify power and independent cutoff

**G2a, 5 V source and controller.** With both servos unplugged, record the TalentCell PB030201-35's actual USB-C output marking and connect it to the Pi USB-C input. Verify access to a Pi 5 V header pin with the audio HAT installed. Connect that 5 V pin through a rated, reachable inline servo cutoff to PCA9685 V+, and connect Pi ground to controller ground. Connect Pi 3.3 V to PCA9685 VCC, SDA to Pi pin 3 and SCL to Pi pin 5. Check wire and connector ratings; leave the shared supply unqualified until loaded testing passes. With power on and servos still unplugged, measure VCC to ground (3.3 V) and V+ to ground (about 5 V), then measure polarity at both empty channel power pins. Check that V+ never reaches Pi 3.3 V or an OpenRB pin. [PCA9685 pinout](https://learn.adafruit.com/16-channel-pwm-servo-driver/pinouts)

**G2b, I²C discovery and shared bus.** With V+ off, enable the Pi I²C bus and scan it. Expect the PCA9685 default address **0x40** unless the board's address straps say otherwise. Record actual addresses for the PCA9685, BNO085 and WM8960; resolve collisions or unreliable reads before moving servos. Power-cycle and repeat the scan with the camera, audio HAT and IMU installed. [Adafruit PCA9685 Pi guide](https://learn.adafruit.com/adafruit-16-channel-servo-driver-with-raspberry-pi)

**G2c, loaded 5 V and cutoff.** The TalentCell's listed USB-C 5 V/5 A output and Pi 5 V header feed are only a candidate for the combined Pi and servo load. Do not infer available servo current from the pack label. Use an appropriate dummy load on V+ before plugging in servos, monitor voltage at the Pi input and controller V+, and record current, voltage droop, Pi throttling or resets, and pack shutdown. Then repeat during G3 with both servos starting and reversing while the camera, audio and LiDAR run. The previous 2 A servo allowance is a test point, not a measured requirement. If the pack, connector or wiring cannot support the combined load, the single-pack arrangement has not passed. Remove V+ through its cutoff and confirm both channel power pins fall to zero while the Pi stays up.

**G2d, independent drive cutoff.** Keep the servos unplugged and the Pi on its 5 V source. Test OpenRB drive power first on a current-limited 11.1 V bench supply with a dummy load at DXL VDD/GND. With Pi USB attached, turn the drive output off and confirm the DXL rail falls to zero after discharge. If it remains powered, resolve the OpenRB jumper or USB power path before connecting motors. For battery operation, resolve the full 12.6 V pack against the XL430's 12.0 V maximum before repeating the test with the installed fuse and switch.

## G3 — identify and move one actuator at a time

Secure the chassis with tracks clear. With power off, unplug the unused actuator for each test. With power off attach only one XL430 to a verified DYNAMIXEL TTL path. Record ID, baud, protocol, operating mode, startup torque behavior, alerts, voltage and temperature for each side. On a direct SDK-compatible TTL adapter, run the read-only inventory from the repository root using its verified path, the expected motor ID and the configured baud:

```sh
python3 software/talos/dynamixel_inventory.py --port "$TTL_ADAPTER" --id "$MOTOR_ID" --baud "$MOTOR_BAUD"
```

The inventory tool pings and reads the motor. Installing a different bridge sketch changes the OpenRB firmware under test. Restore the intended firmware and recheck G2 before motion.

On verified motion firmware, start at zero command, enable one raised track, request a small bounded movement and stop. Record physical direction, reported velocity/position, current or load telemetry actually available, command expiry and the response to switching off actuator power. Repeat on the other side.

### G3 camera head — pan and tilt servos

Use the [PCA9685 channel and power schedule](hardware-v2.md#power-and-signal-connections) after G2. Keep the tracks disconnected and servo V+ cutoff within reach. Confirm channel 0 reaches the fixed pan servo plug and channel 1 reaches the moving tilt plug. For a positional servo, start at a nominal 1500 µs neutral pulse in a roughly 20 ms frame; qualify actual limits on the installed mechanism. [PCA9685 Pi guide](https://learn.adafruit.com/adafruit-16-channel-servo-driver-with-raspberry-pi) · [MG90S pulse reference](https://components101.com/sites/default/files/component_datasheet/MG90S-Datasheet.pdf#page=2)

1. With both servos unplugged and V+ off, command neutral on channels 0 and 1 from the Pi. Measure each output signal against controller ground and record period and pulse width. Check the channel map before applying V+.
2. With power off, release the pan horn load while securing the servo body. Connect **pan only** to channel 0 and enable V+. Record startup movement, voltage at the servo, source current and Pi stability. Turn power off before moving connectors; repeat with **tilt only** on channel 1. Stop if a servo chatters, stalls, heats, fails to respond or pulls the rail down.
3. For each unloaded servo, command small changes around measured neutral, for example 1500 → 1450 → 1500 → 1550 → 1500 µs. Record physical direction and repeatability. With power off, refit the pan horn with the yoke forward and the tilt horn with the camera level; confirm spline and centre-screw retention.
4. Hand-sweep the assembled head with power off to find free motion and cable limits. Power one servo at a time, advance in small steps within the free range, and record the first safe pulse limits in each direction. Stop before printed contact, ribbon tension, lead pull, servo buzz or a current rise indicating a stall. Verify return to neutral without binding.
5. Connect **both** servos with power off. Command neutral on both before enabling V+. Move pan and tilt separately and together within measured limits. Monitor voltage at the Pi and at both servo outputs during simultaneous starts and reversals, source current, Pi throttle/reset state, signal jitter and cable clearance. Repeat with the deck seated. Retain channel map, pulse limits, observed angles, voltage/current traces and failed poses.
6. Test Pi command-process exit, I²C interruption and Pi reboot with the head free and V+ cutoff reachable. Record any unexpected servo motion or stale output. Define safe startup and command-loss behavior in the final Pi controller before mobile use. Remove V+ and verify the servos de-energize while the Pi remains up.

## G4 — faults on the raised robot

With both tracks raised and power within reach, start from zero, request a slow movement, then stop sending commands. Verify the tracks stop. Repeat with a host disconnect and an OpenRB reset. Clear pending commands and cycle actuator power. Verify the tracks stay still until a fresh motion command, and record any head movement on power-up. Confirm the drive switch stops the tracks and the separate servo V+ cutoff stops the head before floor use.

## G5 — first floor run

Use the qualified battery configuration and a reachable actuator-power switch on a level, clear floor. Begin with short low-speed straight segments, then turns and stops. Check track direction/slip, fastener witness marks, cable clearance, battery and servo voltage, temperature and Pi throttle flags. Inspect the idler caps, axles, tracks and head before increasing duration or load.

## G6 — moving camera, LiDAR and IMU capture

Record synchronized or time-correlated camera frames, scans, stereo audio, BNO085 reports, commands, wheel feedback and power/fault state through a straight segment, turn and stop. Document timestamp origins, clock offsets, frames, gaps and calibration. Replay on another host and match observed turns and stops to commands and IMU/scan data. Retain failed or partial episodes with their limits. Simulation and stationary recordings do not qualify this gate.
