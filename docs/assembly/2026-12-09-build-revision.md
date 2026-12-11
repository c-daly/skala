# 2026-12-09 — Version 2 workshop build

This dated decision has been superseded for the camera-servo path by the 2026-12-11 PCA9685 wiring plan. The current build uses Raspberry Pi 5, ROBOTIS OpenRB-150, Adafruit 4754 BNO085 and a confirmed PCA9685 for the two camera servos. The finished robot still requires measured power, mechanical retention and independent cutoff results.

Use [assembly v2](assembly-v2.md), [BOM v2](bom-v2.md), [hardware v2](hardware-v2.md), [commissioning v2](commissioning-v2.md) and [telemetry v2](telemetry-v2.md) together. V1 is deprecated for current work. It preserves the earlier OpenCR, Pi 4, sensor and recovery procedures at their original addresses. Historical measurements stay attached to the hardware on which they were taken.

The drive branch has its own reachable switch; the separate 5 V servo V+ branch requires an independent cutoff. E04 and W03–W05 belong to the earlier mushroom-button/relay proposal. The [PCA9685 installation](assembly-v2.md#111-connect-the-camera-servo-controller) and [power/cutoff check](commissioning-v2.md#g2--verify-power-and-independent-cutoff) describe the current build.

The short pan-servo lead drove the [rear-exit P13 revision](assembly-v2.md#101-fix-the-pan-servo-and-base). The replacement turns the servo around its existing shaft axis and routes the lead straight toward the battery bay. Only P13 needs reprinting for this change. Check plug reach with the actual lead and deck in place.
