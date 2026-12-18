# Skala handoff — 2026-12-08 — deprecated v1

**Deprecated v1.** For the Pi 5 / OpenRB-150 / BNO085 / LM2596 build use [Current workshop handoff](HANDOFF.md). The material below is retained for the hardware revision and test history it describes.

The OpenCR failed after its December UART recovery. Skala will use one ROBOTIS OpenRB to control the track motors and one Adafruit BNO085 (BNO080) STEMMA QT / Qwiic breakout for orientation and inertial sensing. In the first OpenRB fit check the available M2 screw stopped at the bare PCB. Measure the screw and corner holes before selecting board hardware. [OpenRB fit check](docs/assembly/p0-assembly.md#mount-the-openrb-150) · [Hardware decision](docs/assembly/s1-system-plan.md#motor-controller-and-imu-change) · [BOM](docs/assembly/p0-bom.md)

The [OpenRB-150 and BNO085 mounts](cad/review/openrb-bno085/README.md) have printable STLs and a checked deck layout. Print one of each for an unpowered fit. The next electrical work is to establish the OpenRB motor and stop interfaces and the BNO085 host connection. The OpenCR flash procedure, UART harness, P9 adapter and onboard IMU calibration below describe the previous build. Powered motor testing remains deferred.

## December 1–5 handoff and bench history

For the replacement hardware, begin with [fit and USB inventory](docs/assembly/commissioning-procedures.md#g03-fit-and-identify-the-replacement-boards), [BNO085 pose checks](docs/assembly/commissioning-procedures.md#g1-bno085-reports-and-body-axes) and the [motor-disconnected cutoff tests](docs/assembly/commissioning-procedures.md#g2-bench-check-for-the-physical-cutoff). The tests are pending.

Read this before changing firmware, wiring, the Pi installation, or the shell. This is a continuation of hardware recovery and Pi 5 migration, not a fresh robot setup.

## OpenCR and motors — 2026-12-05

**Powered retest after removal from the robot.** With the drive battery supplying the OpenCR, the operator measured 11.44 V at J10 (switched input) and 11.9 V at the socket immediately above the slide switch, J9 (regulated 12 V). The earlier input collapse was absent at the time of these readings. The Pi recognized the DTECH. With its black lead visually confirmed on J3 pin 2, a two-minute D0/D1 serial capture at 115200 8N1 spanned a normal reset and received zero bytes, including during read-only queries (see `.local/opencr-recovery/track-control/offboard-runtime-ba_ufjxz/serial.log`). The operator subsequently measured 5 V at J7 (system 5 V) on battery and confirmed the red PWR LED (LD1, 3.3 V indicator) was on. These readings establish the switched input and both regulated outputs were up during the off-robot battery checks. With the board powered off its mount, the operator did not see a rapid STS blink after the ROBOTIS PUSH SW2 and RESET recovery sequence. The operator then read 0 V at JP3 pin 3 (MCU_NRESET) before, during, and after pressing RESET, referenced to J10 ground. At adjacent JP3 pin 4 (system 3.3 V), the operator then reported 1.16 V against the same ground and observed the PWR LED was off. The earlier J7 5 V and J10 11.44 V readings were not simultaneous with the low 3.3 V rail. If the board switch was on, 1.16 V is below the reset supervisor threshold and accounts for reset remaining low. Which supply stage or load caused the undervoltage remains unknown. The cause of the earlier input collapse is still open.

**Motors isolated and positive feed checked.** The operator confirmed the bench supply display stayed low until the OpenCR was switched off, and that the drop occurred with both motor cables unplugged and also with them connected. In a later check at the instructed 11.1 V, 0.25 A limit, the operator saw the bench CC indicator lit while both the supply's voltage display and the meter across J10 read low. Asked whether the low voltage was tenths or several volts, the operator recalled possibly 0.04. The operator recalled a steady 0.25 A on the supply display during this test, matching the configured limit with CC lit. The exact voltage on each instrument and the current display before switch-on were not recorded. The reported 5 A from an earlier run remains unverified. Both are now unplugged. A 100 Ω, ¼ W resistor directly across the bench clips measured 3 V (about 30 mA). The T-plug lead and board were outside that test. With power disconnected, the T-plug lead mated, and the board switch on, the resistance from the red supply-side contact to J10 positive repeatedly returned to 0 Ω, with brief readings up to about 90 Ω. This establishes continuity through the positive lead, J14, F2 and the switch at the moments it read zero. The cause of the excursions and the behavior under load are unresolved.

**Unpowered rail checks at the bench.** The operator reported the connector and mounting area looked clear. With the OpenCR unpowered and the DTECH unplugged, the AM33D on its 200 Ω range settled at `OL` from ground to the positive contact on J7 (5 V), J9 (12 V), and J10 (switched input). No steady low resistance was observed at those sockets in the measured polarity. The cause of the powered voltage drop remains open. This bench supply previously ran the tracks successfully. A separate load test through the T-plug lead is optional. The leading suspect is the OpenCR input or onboard power circuit. Current limiting was subsequently confirmed on the 0.25 A run. The operator recalled approximately 0.04 V and a steady 0.25 A display with CC lit. The separate supply and J10 voltages were not recorded.

**Unpowered input check and current-limited bench test.** The drive battery used its T-plug adapter. For the bench test the operator removed that adapter and connected the supply's own T-plug lead directly to the OpenCR. Across the unpowered input the meter briefly showed about 9–10 (range unspecified), then settled at `OL` with the board switch in either position. The transient lasted longer with the switch on. On the 11.1 V bench test with the limit reduced to 0.25 A, the operator saw the supply voltage drop immediately when the OpenCR switched on. Its settled voltage, actual current and CV/CC indication were not recorded for that run. The subsequent unpowered visual inspection is recorded above.

**Bench comparison display, operator report.** The supply was set to 11.1 V. The operator identified the two displayed figures as approximately 0.25 **V** and 5 **A**. If these were simultaneous live readings with output enabled, they indicate a likely current-limited output. Whether the 5 A value was actual output or the current setting has not been verified. The Pi saw no DTECH USB enumeration during this comparison, so there is no simultaneous OpenCR voltage or rail sample. Gamepad drive remained stopped during the bench comparison.

With the DTECH unplugged from the Pi, the operator observed the OpenCR PWR light staying on from the drive battery alone. A second light near the board's USB port blinked. Its identity and cadence are unconfirmed. The operator can measure the pack disconnected but has no accessible in-circuit voltage measurement with the current connector.

**Drive pack meter comparison.** The operator measured 11.6 V on the separate nominal 11.1 V pack. After normal OpenCR startup, with the motor rail off, three successive `POWER?` replies one second apart read 8.55, 5.27 and 5.25 V. The next query timed out. The pack reading and the board readings were taken at different times and points. The evidence does not yet distinguish pack voltage collapse under load, a connection or board power fault, or a measurement fault. The motor rail stayed off during the samples. Log: `.local/opencr-recovery/track-control/floor-voltage-yhnmw9am/disarmed-power.log`.

**Floor session Bluetooth check.** A PS-button wake briefly connected and then dropped before Linux registered input. With the controller flashing after SHARE + PS, the Pi scanned for its saved address, requested a connection, and registered the joystick using the existing bond. The production reader saw fresh input on 59 of 60 polls over 1.2 seconds with L1 released and the left stick centered. The local drive service remained stopped.

**OpenCR communication restored on the floor.** With the signal leads left seated, the operator switched off the OpenCR and unplugged the DTECH USB plug from the Pi, observed the power light go out, powered the OpenCR normally from its drive battery, then reconnected the DTECH. The runtime replied `bench disarmed sw1=released sw2=released d8=closed d7=low simulated_stop=clear` and `power input_V=8.14 rail=0`. The sequence restored the link without establishing which change was responsible. This is a board-input reading on the pack the operator described as 11.1 V. Pack terminal and cell voltages are unverified. No floor drive was attempted. Verify the pack identification and condition before using it.

**First battery-powered floor preflight.** The operator confirmed separate Pi 5 V and OpenCR 11.1 V supplies. The Pi reported 900 mA of advertised current at boot, a 4.95 V input sample, and `get_throttled=0x0`. The DTECH kept its stable by-ID path while its kernel name changed to `ttyUSB0`. The gamepad remained bonded, but its first reconnect did not persist. The OpenCR power LED was on. The Pi received no valid runtime heartbeat or power reply, including across a normal RESET. Five of six deliberately unterminated, unrecognized ASCII messages coincided with short corrupt receive bursts. Both 2.1-second idle windows returned zero bytes. This points to a serial signal or reference issue without identifying a particular connection. The capture and comparison are under `.local/opencr-recovery/track-control/floor-runtime-7d9s7dxa/`. No arm or motion command was sent.

**Local gamepad steering and stops.** The operator confirmed that steering left on supports moved the right upper tread toward the nose and the left toward the rear. On the first steering run, the stick centered about 1.4 seconds before Circle disarmed the OpenCR. On the second run, releasing L1 disarmed it. The forward run below tested releasing L1 with the stick still deflected. Floor travel and steering under load are pending until the bench supply and desktop peripherals can be disconnected. The on-demand `skala-gamepad.service` is stopped, and the final `POWER?` read was `input_V=11.05 rail=0`. The session journal, stick and encoder traces, and final power check are in `.local/opencr-recovery/track-control/gamepad-18fS7GHU/`.

**Local DualShock drive on supports.** With L1 held and the left stick forward, the operator saw both upper treads move toward the nose. Releasing L1 stopped both tracks. In this run the right encoder (ID 1) moved −660 counts and the left encoder (ID 2) +642 over approximately five seconds of feedback. The OpenCR reported disarmed with D7 low, and the separate power check confirmed `rail=0` at 11.06 V. The first, shorter gamepad run gave only about 1.2 seconds of encoder movement and no visible tread motion. Controller and encoder logs are in `.local/opencr-recovery/track-control/gamepad-18fS7GHU/`.

**Camera carrier.** The carrier is unfinished. The operator will finish it before connecting the pan and tilt microservos. Track and gamepad commissioning can proceed independently.

**Local Bluetooth controller.** The gamepad identifies as a DualShock 4 (`054c:09cc`, Bluetooth name `Wireless Controller`). The Pi confirmed `Bonded: yes`, `Trusted: yes` and `Connected: yes`, and registered the joystick at `/dev/input/js0` for this session. A read-only input check captured left-stick movement and both the press and release of L1. Pairing mode on the Pi was turned off afterward. The [local gamepad mode](software/talos/README.md#local-dualshock-4-track-controls) maps the left stick to motion and L1 to hold-to-drive. The Pi can read the same controller’s fresh Bluetooth report timestamps through the installed udev rule. The linked user service starts on demand.

**Both tracks drove forward on supports and stopped.** The Pi issued an eight-second local drive command with left ID 2 at +2 rpm and right ID 1 at −2 rpm. The operator saw both upper treads travel toward the nose and both stop at the end. Left encoder counts increased from 2729 to 3681 (+83.7°) and right counts decreased from 3320 to 2261 (−93.1°) during the command. OpenCR disarmed and reported the motor rail off at 11.06 V. For the ROS telemetry driver's signed left/right arguments, this chassis uses `--drive 2 -1`. Floor travel and stopping under load still need a local test. Log: `.local/opencr-recovery/track-control/runtime-launch-q8bon9FP/both-forward-VKYKkk45.log`.

**Eight-second right-track jog.** With the chassis raised, the Pi commanded +2 rpm on ID 1 (right) and zero on ID 2 (left). The operator saw the upper right tread move toward the rear. Right-side chassis-forward travel therefore requires a negative command. ID 1 advanced from 2251 to 3303 counts (92.5°) during the command. ID 2 held at 2729 across all 79 of its samples. The OpenCR disarmed and reported the motor rail off at 11.06 V. Log: `.local/opencr-recovery/track-control/runtime-launch-q8bon9FP/right-marked-jog-77zTqfzk.log`.

**ID 1 is the right track. ID 2 is the left track.** With motor power off, the operator moved the right tread alone and saw its rear sprocket turn. ID 1 went from 3854 to 2251 counts and ID 2 from 1821 to 1820. A second torque-off read confirmed those positions. With power off again, the operator moved the left upper tread toward the nose and saw its rear sprocket turn. ID 2 went from 1820 to 2729 while ID 1 held at 2251. Both motors reported zero speed after the test and the OpenCR disarmed with the rail off. In `.local/opencr-recovery/track-control/runtime-launch-q8bon9FP/`, the earlier filename `left-tread-manual-feedback.log` refers to the first hand check, which the operator clarified was on the right. The subsequent left check is in `confirmed-left-hand-feedback.log`.

**Four-second raised-track jog.** The operator also saw no tread movement during a second ID 1 jog at the same 2 rpm. Across 40 feedback samples ID 1 advanced 3355→3838 counts; it then rested at 3854 (499 counts or about 44° from the starting position). Across 39 jog samples ID 2 stayed at 1821 and remained there at rest. Both resting velocities were zero, and the OpenCR confirmed disarmed with motor power off. Encoder travel alone does not establish tread travel, the physical motor side or a specific mechanical fault. Logs: `.local/opencr-recovery/track-control/runtime-launch-q8bon9FP/four-second-jog-id1.log` and `four-second-jog-resting-feedback.log`.

**First raised-track jog, 11:49 EST.** With the chassis supported, the Pi commanded ID 1 to 2 rpm for one second and ID 2 to zero. The operator saw no tread movement. ID 1 sampled 3296 to 3343 encoder counts during the command, then rested at 3355 across four subsequent torque-off readings. ID 2 sampled 1820 throughout the command and rested at 1821. Both reported zero speed at rest. The OpenCR disarmed and reported the rail off at 11.05 V. Physical side and track direction were still unknown after this jog. Logs: `.local/opencr-recovery/track-control/runtime-launch-q8bon9FP/first-jog-id1.log` and `first-jog-resting-feedback.log`.

**Current bench state, 11:46 EST** — The DTECH uses the runtime wiring: white to Arduino D0, green to Arduino D1 through the jumper that passed the independent signal test, black to J3 pin 2 and red disconnected. Both XL430s are connected. The Pi received the complete `skala-track v=1` reply and verified IDs 1 and 2 by broadcast and addressed register reads at 57,600 baud. Both motors were set to velocity mode (1) with torque off. Subsequent rail power cycles and addressed reads confirmed mode 1 on both, torque 0, hardware error 0 and 25 °C. The final runtime check passed with OpenCR disarmed, D8 closed, the stop latch clear and the motor rail off. No velocity command was sent. Evidence: `.local/opencr-recovery/track-control/runtime-launch-q8bon9FP/motors-velocity.json` and `runtime-final.json`. The next motion test is a short raised-track jog to observe motor ID, side, direction and stopping.

**Installed firmware** — The Pi flashed the [track-control release](firmware/opencr_reflex/releases/2026-12-05-track-control/README.md) over J3 after polling across a BOOT-held reset. The 148,168-byte application at `0x08040000` matched the release binary. The independent 1 MiB readback matched the expected image byte for byte, including the original bootloader. Full-chip SHA-256: `f58a143e71c96b48dbea654ab61f4a386c4556ec3298ddc7652e74433df5b693`. The pre-write backup, post-write readback and programmer logs are under `.local/opencr-recovery/track-control/flash-20261205-105804/`.

At first normal startup after that flash, both motors were physically connected. No runtime bytes arrived through the DTECH, including after a normal reset. With the HAT's physical pin 16 (GPIO23 input with weak pull-down) connected directly to the reported OpenCR D1 socket and common ground through the DTECH, the line stayed high through a three-second reset and did not transition in response to `HELP`, `STAT?`, `POWER?` or `TRACK?` sent on D0. The supply showed 11.1 V and 0.112 A. With the board off, the same HAT pin and jumper correctly detected the DTECH's 200/400/200 ms control pulses and three 115200-baud test transmissions. The GPIO trace missed edges within serial frames, so use it to detect activity; use a hardware UART for reliable payload decoding. Control capture: `.local/opencr-recovery/track-control/runtime-launch-q8bon9FP/control-edges.bin`.

At 11:38 EST the calibrated jumper was back on D1 and the DTECH leads were on J3. The Pi captured 77 application-length D1 bursts around 6.9 ms each. The last five intervals were 999.94–1000.03 ms. Fragments of the status line, including `simulated_stop=clea`, decoded at 115200 8N1. The heartbeat returned after the attempted BOOT-held reset. The ROM gave no chip ID on J3, so the Pi withheld GO and performed no upload or memory write. This confirms application execution and D1 transmission with the installed track image. Trace and session log: `.local/opencr-recovery/track-control/runtime-launch-q8bon9FP/`.

Both motor cables were unplugged during the early flash attempts. On the confirmed powered start around 02:38 EST, J3 returned zero bytes to synchronization and read-only GET ID at 115,200 and 38,400 baud. At 02:41 the kernel logged the operator's USB reset of the DTECH and reattachment on ttyUSB1. No chip ID followed. The updater stopped before any write. Those checks located the failure before flashing and left that start's boot mode unknown.

At 10:32 EST the operator confirmed BOOT-held power-on with the DTECH disconnected from USB. The Pi saw the same adapter reappear after 27 seconds on USB port 2-2, the same unplug interval and port as the verified 00:34 upload. The cold and resumed identification attempts both failed before writing. Direct GET ID at 115200, 38400, 57600, 19200 and 9600 also returned zero bytes during this powered session. The two programmer logs are under `.local/opencr-recovery/track-control/flash-20261205-103238/` and `flash-20261205-103250/`. USB reconnect timing alone does not distinguish these attempts. A normal-start D1 status stream gives a positive control for observing whether the application runs again after a BOOT-held start.

At 10:40 EST the green receive lead was moved to Arduino D1 for a normal startup. White remained on J3 pin 4 and black on J3 pin 2. The DTECH re-enumerated and a raw receive-only capture at 115200 8N1 recorded zero bytes for over 90 seconds (`/tmp/skala-d1-raw-c4kxmpfb.log`). STS was reported dark or steady. The expected normal-start status was absent, so comparing D1 silence across another BOOT-held start cannot establish boot mode.

The subsequent Pi-side loopback joined white to green through the same D1 jumper with the board off and both signals disconnected from it. All 26 bytes matched at each of 115200 8N1, 115200 8E1 and 38400 8E1. This verifies the Pi, DTECH transmit and receive paths, and that jumper at test time. The board sockets, board execution, and common ground were outside the loop.

At 10:48 EST the complete normal runtime connection was restored (green on D1, white on D0, black on J3 pin 2), with the motors still unplugged. The Pi received the once-per-second disarmed status and an `INFO` response. At 10:49:56 a read-only `CAPS` request received `inventory supported` three milliseconds later. D8 reported closed, D7 low and the stop latch clear. These records verify bidirectional application communication at 115200 8N1 after normal startup. The earlier silent D1 capture did not isolate which physical or startup change restored it. Logs are `/tmp/skala-runtime-capture-vkk84h95.log` and `/tmp/skala-boot-mode-BUaL5n.log`.

With runtime wiring and USB untouched, a BOOT-held reset stopped that heartbeat. The last valid line arrived at 10:50:38 EST; the same open port recorded at least 48 seconds of silence afterward. This controlled observation establishes a change in application output. A J3 chip-ID response is still required to identify the factory loader.

At 10:52:58 the DTECH reopened on J3 at 38400 8E1 and held TX idle. After confirmation of the same BOOT-held reset sequence, both synchronization and GET ID returned zero bytes at 10:53:32–33. The updater exited before backup, erase or write. The Pi could observe the reset's effect on the earlier D1 session, but J3 alone supplied no observation of boot selection on this attempt. Trace: `/tmp/skala-confirmed-boot-j1SPTk/output.log`.

At 10:57 EST the Pi held the same DTECH open at 38400 8E1 and polled with the STM32 sync byte approximately every 170 ms **before and during** a BOOT-held reset. There was no replug or wiring change. At 10:57:52.930 it received `79` (ACK), followed by the exact GET ID response `79 01 04 49 79`. A second GET ID after both buttons were released returned the same result. This positively identified the STM32 loader on J3. Capture and updater output are in `.local/opencr-recovery/track-control/button-retry-1eNtXR01/capture.log`. This is the observed successful sequence; timing has not been isolated as the sole cause of earlier misses.

`scripts/skala-robot-check` checks runtime status by default, `--j3` checks the programming link, and `--motors` runs broadcast and addressed checks from the runtime UART. The report distinguishes current replies from the last complete motor inventory. The enabled user service `skala-startup-check.service` runs the default motor-power-free check when the Pi starts. The next physical milestone is a Pi-commanded track turning and stopping, followed by a short level-floor drive.

The operator reports roughly four rounds of this same flashing problem. This Pi, DTECH, and J3 connection have already completed a flash with a full byte-for-byte readback. Treat the failure as intermittent. The operator has asked to put the meter aside and leave the wiring in place. Before requesting another bench action, check the results below and explain what new observation would change the diagnosis.

Both XL430s were verified together at 57,600 baud on the OpenCR. The isolated second motor was assigned ID 2 and retained it after power cycling. The first motor is ID 1. Both reported model 1060, firmware 48, operating mode 3 and torque off at commissioning. The saved joint inventories and the full verified ID-assignment image are under `.local/opencr-recovery/id-assignment/flash-20261205-003408/` on the Pi.

The track-control release passed simulated stop, watchdog, fault, motion and serial-client tests before installation. The Pi updater at `.local/opencr-recovery/track-control/flash_verified.py` compared the pre-write backup against the ID-assignment image (full-chip SHA-256 `6a102c65a14aa0e1feadd14c4c2ee6ccfd74c0773787a2f5c4f91323504f5dbd`), programmed the application and checked all 1 MiB.

At 01:19 on December 5, the Pi retried the track-control installer with both motor cables disconnected, J3 untouched, and the original DTECH re-enumerated. The initial chip identification still timed out. The attempt stopped before erase or write. Removing the motors did not restore programming. The trace is in `.local/opencr-recovery/track-control/flash-20261205-011941/identify.log`.

The Pi-side USB capture `.local/opencr-recovery/track-control/usb-trace-20261205-012304.log` shows successful DTECH bulk OUT completions for the 115200-baud synchronization byte and two chip-ID requests, with zero payload bytes on bulk IN. The receive requests were canceled when the port closed. A subsequent BOOT-held reset used 38400 8E1 from the first byte (the STM32F74 autobaud workaround in ST AN2606); that also received zero bytes. No flash operation followed. These observations do not identify the MCU boot mode or measure the TTL signals at J3.

During the boot-selection check on December 5, the operator observed the rapid STS blink after power-on with PUSH SW2 held and again with PUSH SW2 and BOOT held together. The ROBOTIS recovery loader has this indicator. Its entire 25,604-byte vendor binary matches the corresponding bytes in the verified 1 MiB backup. Both observations are consistent with the flash-resident ROBOTIS loader running; the second startup did not demonstrate entry into the STM32 factory UART loader. The blink alone does not establish the voltage at BOOT0 or whether a power cycle actually reset the MCU.

In the follow-up from the blinking recovery loader, holding RESET stopped STS blinking. The operator held BOOT before releasing RESET and released BOOT two seconds later, with SW2 released throughout. A first 38400-baud synchronization byte again drew no reply and no write occurred. RESET visibly affected execution. SW5 connects 3.3 V to BOOT0 (U6 pin 138); R73 is the 10 kΩ pull-down on schematic page 1. The BOOT0 level at reset release has not been measured.

The [track-control release and Pi commands](firmware/opencr_reflex/releases/2026-12-05-track-control/README.md) cover drive commissioning. To reproduce the latest ROM handshake, run `bash scripts/skala-robot-check --j3 --wait-for-reset 60` with the powered adapter already on J3. When the poll is ready, hold BOOT, tap and release RESET, then release BOOT after two seconds. The verified response is `79 01 04 49 79`. The runtime connection is white to D0, green to D1, black to J3 pin 2.

## December 1 baseline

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

On 2026-12-04 the Pi flashed the discovery application through the DTECH adapter with `stm32flash 0.7`. For this 132024-byte image, the verified write arguments were `-c -b 115200 -m 8e1 -S 0x08040000:132024 -f -v -w IMAGE.bin` after the initial handshake. Use an explicit absolute address and the actual binary length. With a regular binary file, this version ignored `-s 5 -e 1` and started writing at `0x08000000`. The affected bootloader and configuration region was restored from the pre-write backup. A full 1 MiB readback matched the backup with only the discovery application replaced. The Pi holds the pre-write backup, expected image, final readback and logs under `.local/opencr-recovery/discovery/flash-7LPhecTK/`.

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
