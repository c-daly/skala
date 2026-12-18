# OpenCR track control over the Pi UART

The two installed XL430s answered at IDs 1 and 2 at 57,600 baud. The Pi communicates with the OpenCR at 115,200 8N1 through the DTECH on D0/D1. The firmware addresses motors by ID. Record which track each ID drives and which sign advances its upper run toward the nose during the raised-track check.

From the repository root, use `/usr/bin/python3 software/talos/opencr_usb.py COMMAND`. The CLI recognizes the robot's DTECH by its USB serial number. Use `--port DEVICE` before the command to select a different adapter.

| CLI command | Action |
| --- | --- |
| `info`, `status`, `power`, `diagnostics`, `imu` | Read the firmware capabilities, arm and stop state, board input voltage and motor rail enable, retained fault details, or raw accelerometer and gyro |
| `discover --baud 57600`, `inventory --baud 57600 --id 1` | Discover motors or read an addressed XL430 inventory |
| `identify --id 2 --seconds 5` | Light the selected motor LED and print its feedback with torque off |
| `feedback --seconds 10` | Sample both motors with torque off. Add `--id 1` or `--id 2` for one track |
| `read --id 1 --address 132 --width 4` | Read an addressed control-table register. Width is 1, 2 or 4 bytes. Output is an unsigned integer. An optional `--baud` selects the diagnostic bus rate |
| `set operating-mode 1 --id 1` | Set and read back an allowed value with torque off. Modes 1 and 3 select velocity and position. Other settings are drive-mode (0 or 1), watchdog (0–25 units of 20 ms), and profile-acceleration (1–10 in motor units) |
| `configure-velocity` | Set both motors to velocity mode. The mode persists across power cycles. Each write is skipped if the current mode already matches, so an interrupted conversion can be rerun |
| `reboot-motor --id 1` | Request a reboot of one motor with torque off |
| `assign-second-id` | Assign ID 2 to the physically isolated second XL430. Use only with the first motor disconnected |
| `jog --id 1 --rpm 2 --seconds 1` | Command one motor while the other receives a zero goal |
| `drive --id1-rpm 2 --id2-rpm -2 --seconds 1` | Command independent signed speeds in ID order. The example signs are motor coordinates. Chassis-forward signs require physical verification |
| `disarm`, `stop` | Drop motor power. Stop also latches. Either command can interrupt a running Pi CLI session from another terminal. With D8 closed and SW1 released, PUSH SW2 acknowledges a latched stop. A fresh arm and enable are required to drive |

## UART protocol

The original inventory, IMU, arm, heartbeat and diagnostic commands remain available. The command `HELP` lists the additions. `STAT?` returns arm status, `POWER?` returns the input voltage and motor rail state, and `TRACK?` confirms protocol support. Commands are newline-terminated ASCII.

1. Starting disarmed with D8 closed and the latch clear, send `ARM` and wait for armed status. Send `KEEPALIVE` every 50 ms throughout the session. Send `TRACK` and wait for `track ready` after motor power stabilizes.
2. With torque off, `FB id` reports motor feedback. `GET id address width` reads a register, `SET id address width value` writes and verifies a supported setting, `BAUD rate` selects the session bus rate and `REBOOT id` reboots one motor. LED control uses address 65, width 1, values 0 or 1. The Pi's calibrated IMU pipeline can request `IMU` during a track session after initializing the sensor once while disarmed.
3. For motion, select velocity mode on both motors first. Send `ENABLE` and wait for `track enabled`. The controller checks each model, mode, torque state, shadow ID and temperature, sets and verifies zero initial goals, sets profile acceleration to 2 and installs a 500 ms DYNAMIXEL bus watchdog before enabling torque. Each fresh enable reapplies these RAM settings.
4. Send `VEL speed1 speed2` at 20 Hz alongside heartbeat. Speeds are signed DYNAMIXEL units of 0.229 rpm, limited to ±21 units (4.809 rpm). `ZERO` requests zero speed. Firmware reports each motor's encoder counts, velocity, inferred load, PWM, decivolts and temperature about ten times per second while driving.
5. `DISARM` drops the rail. A D8/SW1 stop, stale host heartbeat or speed command (250 ms), drive communication error or motor temperature of 60 °C cuts the rail and latches the stop. Only a velocity or zero command renews the motion timeout. A controller hardware watchdog is activated on the first torque-enable sequence.

The binary is 148168 bytes, linked at 0x08040000, SHA-256 `fd96b3d3b07cd68d9ac3c23dd96e5962a570ad5268acd49a8a78b8469a6feee9`. It was built with OpenCR core 1.5.3 and Arm GNU 13.3.Rel1. The earlier [build recipe](../2026-12-01-uart1/README.md) uses the same toolchain. The [XL430 control table](https://emanual.robotis.com/docs/en/dxl/x/xl430-w250/#control-table) defines register units and EEPROM persistence.
