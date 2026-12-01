# UART IMU diagnostic build

Adds a disarmed-only `IMU` command to the [UART bench firmware](../2026-12-01-uart1/README.md). Wiring, serial formats, application address and bootloader preservation requirements are unchanged. The command initializes the vendor IMU driver on first use, checks its detection result and returns accelerometer and gyroscope raw integer counts. Sensor initialization contains delays and is therefore excluded while armed. No motor power or relay activation is added.

Expected responses:

```text
imu detected=0
imu detected=1 acc_raw=x,y,z gyro_raw=x,y,z
```

The second response means the vendor driver recognized a supported IMU at initialization. Changing measurements during controlled movement are still required to establish basic sensor function. These raw values do not establish calibration, attitude accuracy, magnetometer health or complete board recovery.

Build completed on 2026-12-01 with the recovered toolchain: 129724 bytes program storage, 41188 bytes global-variable memory and a 130968-byte application binary. [manifest.json](manifest.json) records source and binary hashes. The vendor architecture and RWX linker warnings match the preceding build. Subsequent flashing and basic sensor validation results follow.

The application was subsequently flashed at 0x08040000, erasing only sector 5, and byte verification passed. A separate 262144-byte bootloader-region readback exactly matched the original backup. See [validation.json](validation.json).

Runtime UART identification and IMU detection passed after return to D0/D1 and normal startup. During manual movement, accelerometer Y raw counts ranged from -10280 to 8310 and gyroscope Z from -1238 to 1433. After movement, the final samples settled near the initial stationary values. Both accelerometer and gyroscope therefore passed a basic movement-response check. No armed telemetry was observed. Calibration, attitude accuracy and magnetometer operation remain unverified.

BOOT-held power-on successfully entered the factory bootloader: with board power off, hold BOOT, switch power on, wait five seconds, then release BOOT. This avoids pressing BOOT and RESET simultaneously. J3 numbering starts at 1: viewed with the header above the processor and LEDs to its left, the outer row starts 2, 4, 6 and the processor-side row starts 1, 3, 5. Black connects to 2, white to 4, green to 3.

Before this build, both PUSH SW1 and PUSH SW2 press/release transitions were observed over UART. The board remained disarmed with D8 open and the stop latched. Motor and relay loads were disconnected. Motor communication and powered output tests remain pending.
