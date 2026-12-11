# 2026-12-09 — Version 2 workshop build

The current build uses Raspberry Pi 5, ROBOTIS OpenRB-150, Adafruit 4754 BNO085 and an owned LM2596 module for the two camera servos. D5/D6 are candidate servo outputs. A PCA9685-type board is an optional bench interface pending identification. The finished robot still requires measured power, mechanical retention and independent cutoff results.

Use [assembly v2](assembly-v2.md), [BOM v2](bom-v2.md), [hardware v2](hardware-v2.md), [commissioning v2](commissioning-v2.md) and [telemetry v2](telemetry-v2.md) together. V1 is deprecated for current work. It preserves the earlier OpenCR, Pi 4, sensor and recovery procedures at their original addresses. Historical measurements stay attached to the hardware on which they were taken.

The bench setup uses the supply’s output switch. The battery build uses one reachable DC on/off switch after the main fuse and before the drive and servo branches. E04 and W03–W05 belong to the earlier mushroom-button/relay proposal. The [illustrated LM2596 installation](assembly-v2.md#111-install-the-lm2596-buck-converter) and [manual cutoff check](commissioning-v2.md#g2--verify-regulator-and-independent-cutoff) describe the current build.

The short pan-servo lead drove the [rear-exit P13 revision](assembly-v2.md#101-fix-the-pan-servo-and-base). The replacement turns the servo around its existing shaft axis and routes the lead straight toward the battery bay. Only P13 needs reprinting for this change. Check plug reach with the actual lead and deck in place.
