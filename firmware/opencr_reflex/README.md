# opencr_reflex — archived controller firmware

**Archived controller firmware.** For the Pi 5 / OpenRB-150 / BNO085 / LM2596 build use [Current controller commissioning](../../docs/assembly/commissioning-v2.md). The material below is retained for the hardware revision and test history it describes.

**Historical firmware as of 2026-12-08.** The OpenCR failed. This directory preserves the firmware and bench results for that board. The replacement build uses OpenRB for motor control and a separate Adafruit BNO085 for the IMU. [Controller and IMU decision](../../docs/assembly/hardware-v2.md)

See the [Pi UART track-control commands and firmware image](releases/2026-12-05-track-control/README.md) for the two XL430 motors. The inventory-only releases below are retained for recovery.

Updated 2026-12-01.

The active bench sketch now uses **Serial1 on Arduino D0/D1 at 115200 baud, 8N1**. See the [UART release and wiring guide](releases/2026-12-01-uart1-imu/README.md) for the distinction between factory flashing pins and runtime pins, build details, and validation scope. The original USB application source and binary remain in the recovery directory.

Local control for the current two-fixed-track robot remains incomplete. The [button/stop and motor-inventory bench sketch](opencr_button_bench/opencr_button_bench.ino), its inventory header, and a previously uploaded binary were recovered from the Pi checkout on 2026-12-01. See the [recovery evidence and limitations](recovered/2026-12-01/README.md). This is bench firmware, not a qualified drive controller. The earlier OpenCR baseline controlled these same motors in a TurtleBot3. Preserve available firmware/configuration evidence; do not assume the board is blank or reset its motors as an inventory step. Skala is leaving the TurtleBot3 application stack behind. Reuse suitable OpenCR/DYNAMIXEL/IMU code where it helps implement Skala's contract, without making TurtleBot3 host packages or launches a requirement.

Motor-bus passthrough through the earlier TurtleBot3 firmware was **untested**. The earlier source review did not find forwarding code, which is narrower than proving that DYNAMIXEL Wizard cannot reach the motors. The recovered Skala sketch instead implements addressed inventory reads through its USB command interface. See [motor access before firmware replacement](../../docs/assembly/commissioning-procedures.md#motor-access-before-firmware-replacement) for the historical baseline procedure.

## Historical USB commissioning before recovery

These retained results describe the earlier USB firmware and connection, not the current UART wiring. The December 1 release above supersedes their transport and power instructions; USB on the damaged board remains unavailable.

USB baseline recorded 2026-11-27 on the Jazzy Pi. USB `0483:5740` enumerated as `/dev/ttyACM0` with a ROBOTIS OpenCR link under `/dev/serial/by-id/`. A DYNAMIXEL Protocol 2.0 read at 1 Mbps from ID 200 returned model `0x5000`, model information `1`, and firmware byte `5`. PCB revision is unknown. The Pi retains `~/turtlebot3_ws/opencr_update.tar.bz2` and the extracted `released_0.2.1.txt` marker. The archive is a recovery candidate. Its SHA-256 is `df13eba4e915c6ab4ed225329c8a02ebd69cd5655675e9d60f72214c4d029518`.

The earlier USB button bench sketch was built with OpenCR core 1.5.3 and Arm GNU Toolchain 13.3.Rel1. The ROBOTIS loader identified `OpenCR R1.0` and verified the application upload by CRC. The original application's flash readback failed before upload. The sketch reports `bench disarmed` over USB, uses active-high SW1 to latch a simulated stop, and accepts SW2 as acknowledgment after SW1 is released. Bench use requires USB power only, with drive battery and motors disconnected.

The physical button test confirmed over USB that SW1 latched the simulated stop, releasing SW1 left it latched, and pressing SW2 cleared it. The sketch reported disarmed throughout.

### D8 switch bench check

The diagnostic firmware accepts `DIAG?` on the runtime UART while disarmed. On the Pi use `opencr_usb.py --port <runtime-port> diagnostics`. It reports the cause and time of the last clear-to-latched transition, arm state at that trip, uptime, and the raw and debounced inputs. The 16 most recent input, latch, or arm changes are listed oldest first. In both event masks bit 0 is D8 open, bit 1 is SW1 pressed, and bit 2 is SW2 pressed. Times are milliseconds since startup. PC2 is D8, with expected GPIO mode 0 (input) and pull 1 (pull-up). A raw high sample can latch the stop immediately, even when it is shorter than the 25 ms required to report D8 open. These records are in RAM and reset on power cycling.

The same command retrieves the last discovery result, including each attempted baud, SDK transmit result, largest queued receive count, first receive byte in decimal, decode results, and any motor identity. A first byte of -1 means none was observed. `dir_after_tx=0` is the receive direction. Input voltage is the OpenCR supply ADC reading. The enable and direction fields are logic levels sampled at the processor. Run `discover` for the two default rates, or `discover --baud <rate>` to ping at a single supported rate without changing motor EEPROM. The separate `inventory --id <id>` reads XL430 registers at 1 Mbps by default. The ID-assignment build also supports `inventory --id <id> --baud 57600`. Discovery and inventory require the closed stop circuit, physical latch acknowledgement when latched, and a guarded arming session. Diagnostic queries only read state.

The D8-enabled build was installed during the earlier USB commissioning. The loader verified flash CRC `670E32`. With USB, the drive battery and the motors disconnected, verify continuity across the loose switch in both positions. Connect the switch between Arduino D8 and an OpenCR GND. On the Rev H schematic, D8 is pin 10 of the ten-position Arduino header JP1, at the end next to D9. Confirm the position against the board markings or the [ROBOTIS header diagram](https://emanual.robotis.com/docs/en/parts/controller/opencr10/#arduino-connector).

After the D8 build is uploaded and the board is powered by USB only, check the status over USB at 115200 baud.

| Action | Expected status |
| --- | --- |
| Start with the switch open | `d8=open`, `simulated_stop=latched` |
| Close the switch | `d8=closed`, stop remains latched |
| Press and release SW2 | Stop clears |
| Open the switch again | Stop latches |
| Press SW2 while the switch is open | Stop remains latched |

Every line should report `bench disarmed`. This check exercises the D8 input and simulated latch. The relay and drive-power cutoff are a separate bench test.

The wired switch passed the USB bench sequence. Opening it latched the stop, closing it left the stop latched, and SW2 cleared the latch with D8 closed. An earlier check confirmed that SW2 leaves the latch set while D8 reads open. The board reported `bench disarmed` throughout.

### Isolated second motor ID assignment

Both motors individually answered as XL430-W250 (model 1060), firmware 48, ID 1 at 57,600 baud on December 4. With only the intended second motor attached, `opencr_usb.py --port <runtime-port> assign-second-id` on the ID-assignment build checks IDs 1 and 2, verifies model 1060 and torque off, and writes value 2 to EEPROM address 7 on ID 1. It reads address 7 back at ID 2 and checks ID 1 for silence before reporting success. If the isolated motor already has ID 2, the same command verifies it without another write. Two motors sharing ID 1 must be isolated physically because an addressed write would reach both. After the rail powers down, use `discover --baud 57600` with the second motor still isolated to verify the new address across a power cycle.

### D7 output bench check

The earlier sketch added a D7 output check. Use USB power and measure D7 relative to GND with the relay, battery, and motors disconnected. The serial interface accepts newline-terminated `ARM`, `KEEPALIVE`, and `DISARM` at 115200 baud. Start with D7 low. With the switch closed and any stop latch acknowledged with SW2, send `ARM` and send `KEEPALIVE` every 50 ms to hold D7 high. Opening D8 or pausing the commands for 250 ms must drop D7 low and latch the stop. Closing D8 and pressing SW2 clears the latch with D7 still low. A fresh `ARM` is required to raise D7 again. `DISARM` should also return D7 low.

The D7 build was uploaded with flash CRC `681EFE`. USB status showed startup disarmed with D7 low, arming with D8 closed, remaining armed during keepalives, and disarming with the stop latched when the keepalives ended. An additional `ARM` while latched left D7 low. Opening the temporary D8 switch during a Pi-driven arm test also produced `disarmed`, `d7=low`, and `simulated_stop=latched`. The actual D7 voltage and relay cutoff still need bench measurements.

### XL430 inventory through OpenCR

The inventory build adds addressed DYNAMIXEL reads at 1 Mbps for one connected XL430. Its Pi command is `/usr/bin/python3 software/talos/opencr_usb.py inventory --id 1` or `--id 2`. The command verifies firmware support before arming, maintains the USB heartbeat during the read, and requests disarm on exit. Motor bus power is enabled only for the inventory request. It can be cut by the independent physical stop. Inventory sends only DYNAMIXEL read requests.

Use the inventory build with the current-limited bench supply, its output cutoff within reach, and only one connected motor. A detached motor should be secured. If the track stays fitted, support the chassis so the track cannot touch the work surface and keep hands and cables clear. The XL430 can be configured to enable torque at startup even during a read-only test. The inventory build was uploaded with flash CRC `C0890A` and advertised inventory support over USB while disarmed. Both motors were unplugged for this verification.

For the battery-input route, the retained [Rev H power schematic](../../cad/vendor/robotis/opencr_rev_h_schematic.pdf) shows the OpenCR's J14 as a male Deans connector, pin 2 positive and pin 1 return. Check that the owned board matches, then verify the polarity and open-circuit voltage on the bench lead before mating the connectors. Switch the supply output off before connecting the lead. Use a mating female pigtail with covered terminals at the board end.

The [S1 software contract](../../docs/assembly/s1-system-plan.md#software-and-data-endpoint) owns requirements: USB device mode; startup disarmed; two identified XL430 velocity channels; command-age timeout separate from the DXL bus watchdog; relay arm/stop input; IMU and motor telemetry; latched fault recovery. D7/D8 are proposed relay/stop pins, D6/D9 reserved head PWM, pending header/timer verification.

XL430 reports inferred load, not measured motor current. Do not implement or advertise a measured-current trip from that field. Camera-head PWM remains gated by its mechanical/electrical release. Flipper pitch and stair control are later scope. Validation requires the guide's fault-injection gates before floor driving.
