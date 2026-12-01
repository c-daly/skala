# OpenCR firmware recovered from the Pi

Recovered 2026-12-01 from the original SD card running on a Raspberry Pi 5 Model B Rev 1.1. The Pi checkout was at `7d6d20e570781c6e96bfed3521f7986ab5d0763a`, following `6b2ed01`, with additional uncommitted changes. Neither commit was in workstation main `60b01d0`. The Pi files were read without modification.

The original recovered working-tree files are preserved in `source/opencr_button_bench/`. The active sketch at `../../opencr_button_bench/` subsequently gained UART transport. The original files' SHA-256 hashes matched the Pi copies:

| File | SHA-256 |
| --- | --- |
| opencr_button_bench.ino | `b0740c577a970ca5347e5c9fc590b5fa7570b8d417828b5734173c15e53a06cc` |
| motor_inventory.h | `97bbaea117bcbbb535f997aa7432f40616d4ac66a17cfa15594808a656f5f0bf` |
| opencr_button_bench.ino.bin | `7baa192e63cad8041b39096271b5126cce85a4c5223815b8e1380a96b6493d20` |

The binary is 123236 bytes, recovered from the Pi's `.cache/skala-opencr.zJi0elFS/inventory/` directory. Its adjacent `flash.log` records loader 1.0.4, board `OpenCR R1.0`, successful erase/write, `CRC OK C0890A C0890A`, `[OK] Download`, and successful jump to firmware. These are historical upload results, not a flash operation performed during recovery. The original log and ELF were also retrieved into the workstation's temporary recovery snapshot.

The Pi's firmware notes identify OpenCR core 1.5.3 and Arm GNU Toolchain 13.3.Rel1. The working-tree source has not been rebuilt and compared byte-for-byte to this binary. The subsequent UART readback below establishes the installed application binary, but does not establish protection settings. This binary is an application artifact; it must not be treated as a complete bootloader-plus-application image. The recovered ELF places the application at `0x08040000`.

## Debug investigation

The recovered sketch and inventory header contain no explicit SWD-disable operations, option-byte writes, or use of PA13/PA14. The recovered core's `variant.cpp` maps Arduino D7 to PC1 and D8 to PC2, and defines `Serial` as USBSerial. The application's 250 ms command timeout is a software stop latch, not a processor-reset watchdog. These observations provide no source-level explanation for failure to read the SWD core ID; they do not certify all linked code or the board's debug hardware.

The firmware starts disarmed and implements USB button/stop telemetry and addressed DYNAMIXEL inventory reads. It is not the planned permanent UART transport. No firmware was flashed, erased, or rebuilt during this recovery. Other Pi-only commits and uncommitted files remain to be reconciled separately.

## Factory UART connection and flash backup

The DTECH adapter enumerated as Prolific PL2303GC on COM4 with driver 5.2.12.0 and no Windows device error. An isolated loopback passed at 115200 baud, eight data bits, even parity, one stop bit, no flow control. TX measured 3.23 V relative to adapter ground.

With the adapter's white TX lead on OpenCR J3 pin 4 (PB11/RX), green RX on J3 pin 3 (PB10/TX), black ground on J3 pin 2, and red VCC disconnected, BOOT plus RESET allowed STM32CubeProgrammer 2.24.0 to activate and identify chip ID `0x449`, STM32F74x/F75x, bootloader protocol 3.1. OpenCR used a separate power supply; ST-Link was removed.

The identification routine emitted `Address not acknowledged: 0x0`. Explicit reads at `0x08000000` succeeded. The complete 1048576-byte flash was read successfully and preserved locally under the git-ignored `.local/opencr-recovery/` directory. SHA-256: `b1706b7a27d97c88446b590216e3b2a36131f9bc291b2ae74e52a8c66ed56c16`.

The 123236 bytes starting at `0x08040000` match the recovered inventory application binary byte-for-byte. UART identification and flash reading are demonstrated; flash writing and the proposed UART application are not yet tested. No erase, write, protection change, or application start command was issued.
