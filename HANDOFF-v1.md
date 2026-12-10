# Skala handoff — 2026-12-08 — deprecated v1

**Deprecated v1.** For the Pi 5 / OpenRB-150 / BNO085 / LM2596 build use [Current workshop handoff](HANDOFF.md). The material below is retained for the hardware revision and test history it describes.

The OpenCR failed after its December UART recovery. Skala will use one ROBOTIS OpenRB to control the track motors and one Adafruit BNO085 (BNO080) STEMMA QT / Qwiic breakout for orientation and inertial sensing. In the first OpenRB fit check the available M2 screw stopped at the bare PCB. Measure the screw and corner holes before selecting board hardware. [OpenRB fit check](docs/assembly/p0-assembly.md#mount-the-openrb-150) · [Hardware decision](docs/assembly/s1-system-plan.md#motor-controller-and-imu-change) · [BOM](docs/assembly/p0-bom.md)

The [OpenRB-150 and BNO085 mounts](cad/review/openrb-bno085/README.md) have printable STLs and a checked deck layout. Print one of each for an unpowered fit. The next electrical work is to establish the OpenRB motor and stop interfaces and the BNO085 host connection. The OpenCR flash procedure, UART harness, P9 adapter and onboard IMU calibration below describe the previous build. Powered motor testing remains deferred.

## December 1–5 handoff and bench history

For the replacement hardware, begin with [fit and USB inventory](docs/assembly/commissioning-procedures.md#g03-fit-and-identify-the-replacement-boards), [BNO085 pose checks](docs/assembly/commissioning-procedures.md#g1-bno085-reports-and-body-axes) and the [motor-disconnected cutoff tests](docs/assembly/commissioning-procedures.md#g2-bench-check-for-the-physical-cutoff). The tests are pending.

Read this before changing firmware, wiring, the Pi installation, or the shell. This is a continuation of hardware recovery and Pi 5 migration, not a fresh robot setup.

## Start here

- **On December 1, OpenCR ran through a USB-to-UART adapter.** Firmware flashing, bidirectional serial communication, both push buttons, and basic accelerometer/gyroscope movement response passed. Motor communication and powered outputs were untested when the board failed.
- **The replacement Pi is a Raspberry Pi 5 Model B Rev 1.1**, running the original Pi 4 SD card: Ubuntu 24.04.5/Noble, kernel `6.8.0-1068-raspi`, native ROS 2 Jazzy. Do not repeat the Humble/Jammy migration or reimage it.
- **Onboard Wi-Fi firmware is missing.** A USB Wi-Fi adapter carries the SSH connection. A repair script is staged, but successful installation has not been reported or verified. This is the most immediate unfinished software task.
- **The Pi camera launcher has been corrected** to use the installed Pi 5 PiSP pipeline. The old launcher forced a Pi 4-only custom libcamera build. Camera hardware was disconnected, so image capture has not been qualified on Pi 5.
- **No robot peripherals are currently attached to the Pi.** Camera, WM8960 audio HAT, LiDAR and OpenCR were disconnected at the audit. Keyboard, mouse and USB wireless were enumerated. The OpenCR UART tests used the Windows workstation directly.
- Motors are installed in the tracked chassis, but disconnected electrically. Electronics platforms are separate from the chassis.
- Code from the Pi and workstation has been reconciled and pushed. Preserve all post-damage recovery work.

## Repository and continuity boundaries

The reconciled baseline is **`609ecfa0302904bc850e39d187a3affa68f71469`**, pushed and verified against `origin/main` on 2026-12-01. This handoff is a subsequent commit.

- Workstation checkout: `~/projects/skala`, branch `main`.
- Pi checkout: `~/skala`, branch spelling **`commision-prep`**. It was fast-forwarded to the same baseline commit and was clean. Do not assume its branch is named main.
- Origin: `git@github.com:c-daly/skala.git` locally; HTTPS remote on the Pi.
- The merge preserves the Pi's earlier `6b2ed01`, `7d6d20e` and `a4fd176` commissioning work, alongside workstation recovery commit `e8069b1`.
- Both checkout states were clean after reconciliation. Recheck before editing; there may be later work.
- Full flash backups and raw local logs are ignored under `.local/opencr-recovery/`. They still exist locally and were deliberately not pushed. Release binaries, original recovered source/binary, manifests and validation records **are** committed.
- Six affected Skala reading notes were synchronized byte-for-byte across `~/projects/vault/10-projects/skala` and `/mnt/c/vault/10-projects/skala`: migration audit, robot connection, commissioning procedures, shell concept, OpenCR control and Pi body software. Those updates were not committed as unrelated vault-repository work. Earlier note copies were backed up under `/tmp/skala-vault-before-checkin-20261201`.

Working conventions:

- Public code/docs must not mention the individual behind the project, by name, relationship, or as “the user”/“the owner.” Use impersonal descriptions of hardware and evidence.
- Code, actual outputs and dated evidence outrank old README claims. Historical USB/Pi 4 procedures remain in the documentation and must not be mistaken for the current setup.
- Keep affected repository/vault records consistent; preserve concurrent edits. Do not run the full vault exporter blindly: it also rewrites many unrelated historical sections.
- Do not directly edit managed `.memory` files. A project handoff is ordinary repository documentation, not a memory-plugin entry.
- Continue authorized work without repeatedly asking permission. Physical actions and local sudo authentication still require assistance. Never request passwords in chat.
- Make hardware instructions practical: probing a tiny button while holding two meter leads was unsuccessful. BOOT-held power-on worked and avoids pressing two adjacent buttons together.
- No powered motor testing is currently requested. Do not restart that work merely because it appears in an old plan.

## Access from this workstation

Windows OpenSSH has a working passwordless host alias **`skala`**, targeting the Pi hostname `TURTLEBOT3`, using the dedicated configuration at `%USERPROFILE%\.ssh\skala_config`.

From Windows PowerShell:

```powershell
ssh -F "$env:USERPROFILE\.ssh\skala_config" skala
```

From WSL, Windows executables under `/mnt/c/Windows/System32/` worked with `WSL_INTEROP=/run/WSL/2_interop`. That socket path is session-specific: recheck it if interop fails. The working executable was `/mnt/c/Windows/System32/OpenSSH/ssh.exe`; use the Windows configuration path, `BatchMode=yes` and a connection timeout. Do not print private-key material or network secrets.

Windows interop, network Git operations, protected Git metadata writes, and writes to the external vault paths required the normal tool escalation mechanism. This is not evidence that the capabilities are absent.

The Pi SSH account **does not have passwordless sudo**. `sudo -n true` returned a password-required error. Stage concrete changes and have authentication completed locally when necessary. APT source files are mode 0600, so unprivileged `apt-cache`/`apt-mark` can emit permission errors or incomplete results; do not infer missing repositories from them.

## OpenCR recovery and current firmware

An overvoltage incident of roughly 11 V through the old Pi's USB power path destroyed that Pi while OpenCR was connected by USB. Smoke was reported only from the Pi. OpenCR no longer enumerated over USB, including attempted recovery. ST-Link was detected by the workstation, but could not obtain the target core ID. Recovery eventually succeeded through the STM32 factory UART bootloader.

Current source:

- `firmware/opencr_reflex/opencr_button_bench/opencr_button_bench.ino`
- `host_serial.h`, `motor_inventory.h`, `imu_diagnostic.h` in the same directory.
- Current installed release: [2026-12-01-uart1-imu](firmware/opencr_reflex/releases/2026-12-01-uart1-imu/README.md).
- Current binary: `opencr_button_bench.ino.bin`, **130968 bytes**, SHA-256 **`296a91e9e37b25201b7bbad07100a230efacb57c5a52342d2a521dbc5ae8736d`**.
- Application address **`0x08040000`**; the image fits in application sector 5.
- Source and binary hashes were rechecked after merging. Do not replace this with the older USB sketch when resolving future conflicts.

The current application is a **bench controller, not a complete robot drive controller**. It starts disarmed, reports D8 stop input and D7 relay state, implements a 250 ms command timeout, and has an addressed XL430 inventory endpoint. `ARM` raises D7; motor inventory powers the DYNAMIXEL rail. Do not treat those as harmless identification commands.

Commands available without arming: `INFO`, `CAPS`, `DISARM`, and `IMU`. Newline-terminated ASCII. `IMU` is accepted only while disarmed because vendor initialization contains delays. It reports raw accelerometer/gyro counts, not calibrated attitude. `CAPS` returning `inventory supported` establishes endpoint initialization, not motor communication.

Last normal status:

```text
skala-bench transport=uart1 baud=115200 format=8N1 diagnostics=imu1
bench disarmed sw1=released sw2=released d8=open d7=low simulated_stop=latched
```

D8 is open because the external stop circuit is not currently connected. A latched stop here is expected. The D7 value is firmware-reported, not an independent voltage measurement.

### Wiring: runtime versus flashing

December 2 adapter change: a smaller WWZMDiB CP2102 USB-to-TTL module
(Amazon ASIN B0BCYRFZJD) is available to replace the DTECH cable. Its operation
has not been tested. For current runtime firmware, connect TXD to OpenCR
D0/RX, RXD to D1/TX, and GND to the existing J3 pin 2 ground. Leave all adapter
power pins disconnected. Verify idle TXD relative to GND is approximately
3.3 V before connecting it to OpenCR; listing supply-voltage claims alone are
not a signal-level measurement. Use 115200 8N1 without flow control. Recheck
the serial device identity/path: the old Prolific COM4 identity does not carry
over to CP2102. The DTECH details below document the previously tested setup.

DTECH model DT-6553; Windows enumerates **Prolific PL2303GC**, COM4, VID `067B`, PID `23A3`, serial `CXALM153609`. The listing advertised PL2303TA, but actual enumeration is GC. White TX idle voltage measured **3.23 V** relative to black ground; adapter loopback previously passed. Recheck COM assignment if devices change.

| DTECH lead | Runtime | Factory flashing |
| --- | --- | --- |
| White TX output | Arduino **D0/RX**, PC7, JP2 pin 8 | GPIO **J3 pin 4**, PB11/RX |
| Green RX input | Arduino **D1/TX**, PC6, JP2 pin 7 | GPIO **J3 pin 3**, PB10/TX |
| Black GND | J3 pin 2 | J3 pin 2 |
| Red 5 V | **Disconnected and insulated** | **Disconnected and insulated** |
| Format | **115200 8N1**, no flow control | **115200 8E1**, no flow control |

OpenCR is separately powered. The Pi/workstation USB powers the adapter, not OpenCR through this three-wire arrangement. Do not reconnect the damaged OpenCR USB socket as the normal data/power route.

Runtime uses **Serial1/USART6**, leaving **Serial3/USART3** available for DYNAMIXEL. The factory bootloader uses USART3 on alternate PB10/PB11 pins. Do not make the runtime host use USART3; it conflicts with the motor bus. Factory bootloader UART is not available on the working D0/D1 pair.

Orientation: components up, board USB socket to the right, motor sockets along the bottom. The right-hand eight-socket DIGITAL header above the processor reads `7 6 5 4 3 2 1 0` left to right: green at second from right, white at far right. Its sockets are female; male jumper extensions were used for runtime.

J3 is the two-row GPIO header above those DIGITAL sockets. Its numbering starts at **1**, not 0, from the left end nearest the LEDs:

```text
Board outer edge:  2 BLACK   4 WHITE   6   8 ...
Processor side:   1 unused  3 GREEN   5   7 ...
```

For flashing, the DTECH female leads connect directly to those male pins; runtime extensions are not required. Switch board power off and unplug the adapter before changing wires.

### Reliable boot entry and programming

Use **BOOT-held power-on**, which succeeded after awkward simultaneous BOOT/RESET attempts:

1. With flashing wires connected and OpenCR off, hold BOOT.
2. Switch OpenCR power on while holding BOOT.
3. Wait five seconds and release BOOT.
4. Leave power on for the handshake/programming operation.

BOOT is not PUSH SW2. STATUS LED state is not a reliable discriminator: the current sketch does not drive it, and the factory bootloader does not announce itself by blinking. There is no direct BOOT-button event available over the current serial protocol.

Windows programmer:

```text
E:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe
```

Version 2.24.0. Connection arguments:

```text
-c port=COM4 br=115200 P=EVEN db=8 sb=1 fc=OFF
```

Use `fc=OFF`, not `flowControl=OFF`. Successful identification reports chip ID `0x449`, STM32F74x/F75x, Cortex-M7, 1 MB flash, bootloader protocol 3.1. The tool emits metadata-read errors at address `0x0` even on successful connections; explicit reads at flash addresses and programming worked. CLI exit status alone is insufficient: inspect the output.

Validated programming pattern, with appropriate Windows output paths:

```text
-c ... -d APPLICATION.bin 0x08040000 -v -u 0x08000000 262144 BOOT_READBACK.bin
```

Confirm `Download verified successfully`, sector 5 only, then compare the 262144-byte readback byte-for-byte with the same region of the original full backup. **No mass erase, option-byte changes or protection changes are required.** Return wires to D0/D1 and power up normally, with BOOT released, to run the application.

Failed handshakes during this session did not erase or change firmware. Some tests were uninformative because power was off or a short monitoring window expired before the physical action. Avoid inferring board failure from those attempts. Long-running logging and a simple power-on boot sequence worked better.

### Backups, build and evidence

Full pre-UART flash backup, local only:

```text
.local/opencr-recovery/opencr-before-uart-20261201-100713.bin
1048576 bytes
SHA256 b1706b7a27d97c88446b590216e3b2a36131f9bc291b2ae74e52a8c66ed56c16
```

Its application slice matched the recovered original inventory binary exactly. Original USB source/binary are preserved under `firmware/opencr_reflex/recovered/2026-12-01/`. The first UART-only release is retained under `releases/2026-12-01-uart1/`, including its exact source snapshot. The newer release contains manifest and validation JSON with stationary samples and motion-response ranges.

Pi toolchain root: `~/.cache/skala-opencr.zJi0elFS`. OpenCR core 1.5.3, Arduino CLI 1.3.1, Arm GNU 13.3.Rel1. The successful compile command is documented in the first UART release. Preserve the C++ extra includes (`algorithm`, `map`, `vector`) used to avoid SDK/Arduino macro collisions. Vendor architecture-name and linker RWX warnings were present in both original and new successful builds.

Builds used isolated Pi directories `/tmp/skala-uart-build.arn06G` and `/tmp/skala-imu-diagnostic-20261201`; these are temporary and must not be the sole source of recovery. Raw logs/ELF/map files are under local `.local/opencr-recovery/` or those temporary build paths.

Basic checks actually passed:

- Application byte verification and unchanged bootloader region.
- `INFO` round trip and periodic disarmed telemetry.
- PUSH SW1 and SW2 press/release transitions.
- IMU detection; acceleration and gyro counts changed during gentle manual tilting/rotation and settled afterward.

Not established: USB recovery, SWD recovery, motor bus communication, powered output operation, actual relay cutoff voltage, calibrated attitude, magnetometer operation, complete robot controller, or Pi-to-OpenCR runtime integration.

## Pi 5 migration: unfinished work

Detailed evidence and scoped actions: [Pi 5 migration audit](docs/assembly/pi5-migration-audit-2026-12-01.md).

### Wireless: next practical step

The Pi 5 includes onboard wireless. SDIO hardware and `brcmfmac` were detected, but the Pi 5-specific firmware/NVRAM and Bluetooth patch files were absent. The USB fallback is RT5370/`rt2800usb`, interface `wlx000f60083c18`; do not disconnect it until onboard Wi-Fi and its SSH route are verified.

Repository script: `scripts/repair_pi5_wireless.sh`. Identical executable staged on the Pi as `~/repair-skala-pi5-wireless.sh`.

```bash
sudo bash ~/repair-skala-pi5-wireless.sh
```

This command was requested but no completion response was received. **Recheck live state before assuming it remains unrun.** It refreshes APT, installs `linux-firmware-raspi` with removals prohibited, and reloads only `brcmfmac`. It refuses to unload an already-up onboard Wi-Fi interface. It does not reboot, flash EEPROM, edit network credentials, change ROS or upgrade the kernel.

After authentication/install: inspect driver logs and interface creation; connect onboard Wi-Fi using an appropriate saved profile without exposing credentials; verify SSH through its new address; only then remove the USB dongle. Bluetooth firmware installation still requires activation/testing, preferably at the planned reboot.

### Camera correction already deployed

`scripts/skala-camera` is installed at `~/.local/bin/skala-camera`; its original backup is `~/.local/bin/skala-camera.before-pi5-20261201`.

- Pi 5 selects `/opt/ros/jazzy` with `ipa_rpi_pisp.so` and packaged libpisp.
- Pi 4 retains `~/.local/share/skala-libcamera` if present.
- Packaged IPA proxy location is `/opt/ros/jazzy/lib/libcamera`, not the old custom build's `libexec/libcamera`.
- Syntax and library resolution passed. With no camera attached, camera_ros initialized libcamera 0.8 and threw `no cameras available`; that is not a capture pass.
- Use the appropriate Pi 5 22-pin-to-15-pin camera cable, check CAM port/explicit IMX708 overlay selection, then save real frames.

### Other migration findings

- Existing KMS overlay repetitions are under distinct model filters, not duplicate Pi 5 settings. Do not remove them based on the earlier mistaken impression.
- `camera_auto_detect=0` and explicit `dtoverlay=imx708` are retained.
- WM8960 uses a custom `skala-wm8960.dtbo`, simple-audio-card and fixed 12.288 MHz clock. RP1 `i2s` resolves, but audio is not qualified. Its I2C probe failure occurred with the HAT disconnected. Review clocking/DAI setup when attached; do not blindly reinstall the vendor driver.
- Vendor WM8960 service is enabled, DKMS lists only `added`, and the kernel sound-card probe reports a parse error. These require investigation with the HAT attached, not a declaration of damaged audio hardware.
- EEPROM 2025-06-13 is running; local default-channel updater offers 2025-12-08. No EEPROM update or reboot was performed. Reassess after APT refresh and schedule with stable power.
- Temperature was about 48 C, `get_throttled=0x0`, NTP synchronized. This is light-load evidence, not final cooling/power qualification. No fan RPM interface was observed.
- Root filesystem had about 5.6 GB free (80% used). Do not launch unnecessary large builds without checking space.
- Desktop Tracker indexing has SQL errors, and logs record unclean shutdowns. No filesystem-repair operation or index deletion was performed; those messages do not by themselves diagnose card damage.

## Robot software and workstation context

- Native Jazzy/Fast DDS configuration is `config/robot/ros-env.bash`: domain 31, localhost discovery.
- Pi user service `skala-foxglove` is enabled and active, listening on `127.0.0.1:8765`. It uses extracted packages under `~/.local/share/skala/foxglove-packages` via a service drop-in. Ordinary package lookup can miss that working installation.
- Physical Foxglove viewer uses the Windows SSH tunnel at `ws://localhost:18767`; simulation uses `ws://localhost:18766` and domain 30. Preserve this separation.
- Existing workstation simulation includes Gazebo Harmonic, SLAM, RViz, Foxglove, WASD and controller teleoperation. This session did not requalify those services. See `docs/simulation/skala-slam.md` and `docs/assembly/robot-connection.md`.
- `scripts/skala-robot-sensors` starts camera/LiDAR and optional WM8960 audio. It is a bounded viewing session, not an always-running sensor service; a child failure stops the others.
- Pi-side tools now committed: `software/talos/opencr_usb.py`, `dynamixel_inventory.py`, `wm8960_audio.py`, and `scripts/test_stationary_sensors.sh`.
- `opencr_usb.py` defaults to the original ROBOTIS USB identity. It accepts `--port`, but automatic DTECH identification and the Pi UART path have not been integrated/qualified. Its `hold` and `inventory` modes arm hardware; never use them merely to test serial access.
- Previous Pi 4 camera/LiDAR/audio recordings and stop-input tests are retained as historical evidence. They do not transfer automatically to the Pi 5 or qualify the damaged/recovered OpenCR outputs.

## Mechanical/design decisions to retain

December 2 correction: the existing P10 Pi plate offsets the PCB 10 mm toward
the USB side and the board covers two lower fasteners. Shared Pi 4/5 mounting
pitch is insufficient to establish fit or maintenance access. A centered-board
replacement candidate is in `cad/review/pi5/README.md`, generated by
`cad/pi5_adapter.py`. It relocates the four adapter standoffs to existing deck
holes and retains the main deck. Cooler, USB-device, shell and physical fit
remain unqualified; do not treat the old recommendation to reuse P10 as valid.

Subsequent physical fit report: the replacement's Pi screw holes appear correct,
but its proposed standoff locations extend beyond the available deck holes.
The candidate is withdrawn. Its passing CAD checks used the repository deck
model, not a verified match to the assembled deck. Preserve the failed candidate
as evidence; establish the available deck-hole layout before another print.

The subsequent requested check preserves original P10's 64 × 96 mm outline
and 48 × 80 mm lower fixing pattern, moving only the Pi pattern to center the
PCB. CAD shows all four lower holes under the PCB and two overlapping hole
pairs (1.118 mm centre spacing). See `cad/review/pi5-centered-original/README.md`.
Those files are review-only, not approved print replacements. No subsequent
mounting arrangement has been selected.

R2 continuation: `cad/review/pi5-r2/README.md` supersedes those failed print
attempts. The tabbed plate's centered Pi holes and outline are retained, with
only its four lower holes moved from Y=±56 to Y=±48 mm (X=−8,+16 mm retained).
Exported STL section checks require eight distinct fastener holes at the
specified centres and sizes. This restores the lower holes to inner deck
rows, outside the PCB outline. The assembly preview shows the exported deck;
physical installation and cooler/USB/shell fit remain untested. Use the R2
filename, not either earlier STL, for the next fit.

See the December 1 section of `docs/design/exterior-shell-concept.md`.

- Prioritize finished appearance and maintenance access; retain the existing black printed parts and red accents, symmetric faceted camera recess, and cut-back cheeks for camera field of view.
- Proceed from CAD to printed fit pieces; the cardboard stage was explicitly skipped.
- Account for Pi 5 connector/cooling geometry, the DTECH adapter, low-profile secured headers/harness, cable clearance and strain relief. Do not assume the existing Pi 4 adapter fit is qualified for Pi 5.
- Proposed permanent serial arrangement: Pi USB → DTECH → secured TX/RX/GND harness → OpenCR, with separate OpenCR supply and unused adapter red lead insulated. A keyed service connector or two-pole break-before-make RUN/FLASH switch could avoid repeated loose-wire moves. Neither has been built or dimensioned.
- Keep room for the wireless dongle until onboard Wi-Fi is verified; it may then be unnecessary.
- Additional modules found: Arducam ToF camera and ultrasonic rangefinder. Exact models remain unknown.
- Accepted ToF direction: fixed low front-centre mount, angled toward the ground ahead, on a removable bracket adjustable during testing. Retain the movable main camera in its existing front role. No ToF range/angle/aperture dimensions, driver qualification or CAD revision exists yet. Ultrasonic placement remains unselected.

## Validation and next actions

### Research dashboard update — 2026-12-03

Foxglove's active workstation layout is now **Skala research telemetry**, imported from
`config/robot/foxglove-skala-robot.json`; the older Skala robot layout remains.
Existing sensor and diagnostic panel settings were preserved from a live export.
Added Audio, Capture quality, Training readiness, IMU and Pi health tabs. See
`docs/assembly/research-dashboard.md` for measurement definitions and the
boundary between visualization and dataset recording.

`software/talos/wm8960_audio.py` now imports `audio_metrics.py` and publishes
`/audio/metrics` at 5 Hz (200 ms windows). Both files were copied to the Pi
after verifying that its old publisher matched repository HEAD. The original
publisher is backed up at `~/.local/state/skala/audio-before-metrics.py` on the
Pi. Unrelated Pi script changes were preserved. The active
`skala-sensor-check.service` was restarted to load the metrics; a real message
contained 3200 frames, distinct stereo RMS values and approximately 0.56 ms
estimated delivery lag. Four known-signal unit tests passed; Foxglove imported
all five tabs without reported panel problems. Hardware time alignment and
physical episode recording remain unimplemented, not validated by this check.

Correction after checking the live Pi: `robot_telemetry.py` and
`scripts/skala-robot-telemetry` existed there and were actively publishing raw
IMU vectors, Pi temperature/Wi-Fi and OpenCR/Pi diagnostics. Both files have
now been copied into this checkout. IMU polling is approximately 5 Hz while
disarmed and pauses while armed; values are raw counts with Pi UART-receipt
timestamps. The dashboard now exposes those streams. Earlier statements
that a physical ROS IMU bridge was absent were incorrect. Motion-ready
continuous calibrated IMU acquisition and action/odometry topics remain gaps.

- **Superseded by the BNO085 selection on December 8.** The earlier proposal was to enable continuous OpenCR IMU telemetry while armed.
  Initialize the sensor before operation, implement periodic sampling without
  delaying motor control or watchdog handling, and update the Pi bridge's
  polling/streaming behavior. This requires firmware changes and a reflash;
  verify timing, units, axes and calibration before using it for motion
  training. The current disarmed-only bench stream is sufficient for now.

Later 2026-12-03 calibration update supersedes the raw-only/5 Hz description:
live camera information now contains 800×600 calibration matrices and
`plumb_bob` distortion coefficients. The Pi loads IMU bias/scale values from
`~/.config/skala/imu-calibration.json` and publishes calibrated acceleration
at `/opencr/imu/accel_mps2` plus gyro bias-corrected counts at
`/opencr/imu/gyro_bias_corrected_counts`. Gyro physical-unit conversion and
orientation are not implemented. The request interval is 0.05 seconds with
a 0.01-second polling timer; a live check measured 17.683 Hz, not a full 20 Hz.
The final OpenCR implementation sampled only while disarmed.
Updated telemetry source and its supporting `OpenCR.read_line(timeout=...)`
change were copied from the Pi. The repository dashboard now selects corrected
IMU topics; the running desktop layout was not reimported because the desktop
automation endpoint was unavailable. Reimport the saved JSON to update it.

At check-in: 19 migration-script unit tests passed; shell syntax and Python compilation checks passed; both release manifests matched source and binary hashes. The build and physical evidence above is stronger than those static checks, but deliberately narrower than full robot qualification.

Recommended continuation order:

1. Recheck Pi wireless repair status and complete authenticated firmware installation if still pending.
2. Verify onboard Wi-Fi connection before removing the dongle; schedule EEPROM/reboot/Bluetooth checks rather than interrupting the current connection unexpectedly.
3. Reconnect and qualify camera, then audio and LiDAR when physical assembly permits. Respect the disconnected state; avoid repeatedly reporting absent peripherals as failures.
4. Fit the replacement board plates on the actual deck and check their cables alongside the Pi 5. Identify the ToF model before finalizing its mount.
5. Return to motor/relay testing only when that deferred work is requested. No motion qualification is implied by successful IMU recovery.

When asked to commit/push, preserve both Pi and workstation work, verify remote HEAD, and confirm clean trees. Never pipe tests through a command that masks their exit status before committing. Keep the local full-flash backup intact even though it is not a Git artifact.
