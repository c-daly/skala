# Skala bench firmware: Serial1 transport

This release moves host commands and telemetry from USB `Serial` to hardware `Serial1` at **115200 baud, 8 data bits, no parity, 1 stop bit**, with no flow control. It preserves the recovered bench stop/arming logic, 250 ms command timeout and DYNAMIXEL inventory behavior. It is not a complete robot drive controller. `INFO` returns `skala-bench transport=uart1 baud=115200 format=8N1` without arming the board.

The exact release source is [opencr_button_bench](source/opencr_button_bench/opencr_button_bench.ino). [manifest.json](manifest.json) records the exact binary and source hashes. The source builds with the recovered OpenCR core 1.5.3, Arduino CLI 1.3.1 and Arm GNU Toolchain 13.3.Rel1. The build reports 122124 bytes program storage and 40292 bytes global-variable memory. The binary is 123380 bytes. The vendor architecture-name warning and linker RWX-segment warning also appeared in the original build.

## Two connections with different purposes

The factory bootloader uses USART3 on PB10/PB11. The normal OpenCR core reserves USART3 on PC10/PC11 for the DYNAMIXEL bus (`Serial3`). The host runtime therefore uses the independent USART6 peripheral (`Serial1`). Move the two host signal leads after flashing.

| DTECH lead | Factory bootloader / flashing | Normal bench runtime |
| --- | --- | --- |
| White TX | J3 GPIO pin 4, D51/PB11 RX | Arduino D0/PC7 RX, JP2 pin 8 |
| Green RX | J3 GPIO pin 3, D50/PB10 TX | Arduino D1/PC6 TX, JP2 pin 7 |
| Black GND | J3 GPIO pin 2 | May remain on J3 GPIO pin 2 |
| Red 5 V | Disconnected | Disconnected |
| Serial format | 115200, 8E1 | 115200, 8N1 |
| Entry sequence | Hold BOOT, press/release RESET, release BOOT | Normal power-up or RESET with BOOT and PUSH SW2 released |

Disconnect board power and adapter USB before moving wires. With board components facing up, USB on the right and motor sockets at the bottom, JP2 is the eight-socket DIGITAL header just above the processor, to the right of the ten-socket digital header. Its labels run left to right `7 6 5 4 3 2 1 0`. Green connects to the second socket from the right (`1/TX`); white connects to the rightmost (`0/RX`). Male jumper extensions fit these female sockets. This mapping was checked against the retained Rev H schematic, top drawing and recovered core `variant.cpp`.

Keep motor leads and relay loads disconnected during communication checks. OpenCR uses a separate supply. The board's USB connector and ST-Link are not needed for this route.

## Build and flash scope

The build used an isolated Pi temporary directory, leaving the original Pi checkout unchanged. With `toolchain_dir` pointing to the recovered toolchain root, the compile command is:

```sh
"$toolchain_dir/arduino-cli" --config-file "$toolchain_dir/cli.yaml" compile \
  --fqbn OpenCR:opencr:OpenCR --jobs 2 \
  --build-path "$build_dir" --output-dir "$artifact_dir" \
  --build-property "runtime.tools.opencr_gcc.path=$toolchain_dir/arm-gnu-toolchain-13.3.rel1-aarch64-arm-none-eabi" \
  --build-property 'compiler.cpp.extra_flags=-include algorithm -include map -include vector' \
  firmware/opencr_reflex/opencr_button_bench
```

The extra C++ includes reproduce the original build's workaround for Arduino macros colliding with SDK standard-library headers. The ELF places the application at **0x08040000**; this release fits within application sector 5. A complete pre-change flash backup is retained locally under `.local/opencr-recovery/`. Never apply this application binary at the bootloader address `0x08000000`, and do not mass-erase or change protection settings as part of this update.

Programming uses STM32CubeProgrammer's normal sector erase plus application download and byte verification, followed by reading and comparing the first 262144 bytes against the pre-change backup. Runtime checks use only `INFO`, `CAPS` and `DISARM`; successful communication does not qualify powered motor operation.

## Validation status

On 2026-12-01, programming through COM4 succeeded and STM32CubeProgrammer verified the application byte for byte. Only application sector 5 was erased. A separate readback confirmed that the first 262144 bytes, containing the bootloader region, exactly matched the pre-change backup. The results are recorded in [validation.json](validation.json).

Runtime communication passed after moving the signal leads to D0/D1 and powering up normally. At 115200 8N1 on COM4, `INFO` returned `skala-bench transport=uart1 baud=115200 format=8N1`, and `CAPS` returned `inventory supported`. After `DISARM`, repeated telemetry reported `bench disarmed sw1=released sw2=released d8=open d7=low simulated_stop=latched`. This verifies bidirectional host UART communication and reports the stop latched with D8 open. It does not independently measure D7 voltage or verify DYNAMIXEL communication. No arming or motor inventory commands were sent.
