# opencr_reflex

Updated 2026-12-01.

The active bench sketch now uses **Serial1 on Arduino D0/D1 at 115200 baud, 8N1**. See the [UART release and wiring guide](releases/2026-12-01-uart1/README.md) for the distinction between factory flashing pins and runtime pins, build details, and validation scope. The original USB application source and binary remain in the recovery directory.

Local control for the current two-fixed-track robot remains incomplete. The [button/stop and motor-inventory bench sketch](opencr_button_bench/opencr_button_bench.ino), its inventory header, and a previously uploaded binary were recovered from the Pi checkout on 2026-12-01. See the [recovery evidence and limitations](recovered/2026-12-01/README.md). This is bench firmware, not a qualified drive controller or UART transport implementation. The earlier OpenCR baseline controlled these same motors in a TurtleBot3. Preserve available firmware/configuration evidence; do not assume the board is blank or reset its motors as an inventory step. Skala is leaving the TurtleBot3 application stack behind. Reuse suitable OpenCR/DYNAMIXEL/IMU code where it helps implement Skala's contract, without making TurtleBot3 host packages or launches a requirement.

Motor-bus passthrough through the earlier TurtleBot3 firmware was **untested**. The earlier source review did not find forwarding code, which is narrower than proving that DYNAMIXEL Wizard cannot reach the motors. The recovered Skala sketch instead implements addressed inventory reads through its USB command interface. See [motor access before firmware replacement](../../docs/assembly/commissioning-procedures.md#motor-access-before-firmware-replacement) for the historical baseline procedure.

The [S1 software contract](../../docs/assembly/s1-system-plan.md#software-and-data-endpoint) owns requirements: USB device mode; startup disarmed; two identified XL430 velocity channels; command-age timeout separate from the DXL bus watchdog; relay arm/stop input; IMU and motor telemetry; latched fault recovery. D7/D8 are proposed relay/stop pins, D6/D9 reserved head PWM, pending header/timer verification.

XL430 reports inferred load, not measured motor current. Do not implement or advertise a measured-current trip from that field. Camera-head PWM remains gated by its mechanical/electrical release. Flipper pitch and stair control are later scope. Validation requires the guide's fault-injection gates before floor driving.
