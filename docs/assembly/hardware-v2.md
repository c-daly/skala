# Skala v2 hardware and wiring

Updated 2026-12-09. Use this wiring plan with the [v2 assembly guide](assembly-v2.md), [bill of materials](bom-v2.md) and [commissioning procedure](commissioning-v2.md). The compute board is a Raspberry Pi 5. The OpenRB-150 controls the two XL430-W250-T track motors. The separate Adafruit 4754 BNO085 measures body motion. One LM2596 module is the bench candidate for the two camera servos.

## Where the parts go

| Part | Position and service access |
| --- | --- |
| Pi 5 and WM8960 | Centered R2 adapter, USB sockets to robot left. Leave access to the CSI latch and microSD before fitting the HAT and LiDAR bridge. |
| OpenRB-150 | On the two left 12 mm standoffs of the rear board group. USB-C faces rear, power terminal forward. The available M2 screw stopped at the bare PCB. Measure the corners and select retention before installing. |
| BNO085 | On the separate right-hand plate with the arrow forward. Move the front-right standoff five 8 mm grid spaces rearward. Photograph the board's orientation for the axis test. |
| B1 drive battery and B2 compute supply | LB-012 across the centre bay. The rear bay is proposed for an owned USB bank after its connector, retention and Pi 5 load checks. Use a Pi 5-compatible bench supply for initial compute checks. |
| E03 stop, E04 relay, E05 fuses, E06 LM2596 | Proposed stop button on the front-right face. The front under-deck area originally reserved for the insulated tray overlaps P13. Measure the actual module, terminals, wire bends, camera sweep and hand access before locating mounting holes. There is no released tray STL. |

## Power and signal connections

```mermaid
flowchart LR
  B2["Compute supply"] -->|"USB-C"| PI["Pi 5"]
  PI -->|"CSI / header / USB"| S["Camera / audio HAT / LiDAR adapter"]
  PI -. "3.3 V I²C bench path" .-> IMU["Adafruit BNO085"]
  PI -. "USB data; check VBUS behavior" .-> RB["OpenRB-150"]
  B1["LB-012"] --> F0["Main fuse near B1 positive"]
  F0 --> K1["K1 normally open power contacts"]
  F0 --> FC["Coil fuse"] --> STOP["Latching stop NC contact"] --> COIL["K1 coil supply"]
  K1 --> FD["Drive fuse"] --> RB
  K1 --> FH["Head fuse"] --> BUCK["LM2596 set to 5.0 V"]
  RB -->|"DXL TTL"| XL["Left and right XL430"]
  RB -. "Two position signals" .-> HEAD["Pan and tilt servos"]
  BUCK -->|"Servo power"| HEAD
```

With the battery disconnected, label both ends of each branch. The diagram shows the intended topology. The terminal-level stop/enable circuit, fuse protection and runtime firmware still require G2 verification.

| Interface | Endpoints and checks |
| --- | --- |
| W12 Pi power | B2 to Pi USB-C. An owned 5 V/3 A bank is a trial candidate. Pi 5 peripheral current allowance depends on the supply. Record loaded voltage, throttle flags and USB startup with the HAT, camera and scanner attached. [Pi power documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply) |
| W02, W06/W07, W08 OpenRB and drives | K1 NO → drive fuse → verified terminal VIN and ground. Check terminal polarity and jumper against the actual board. Use USB-only mode with drive power and motors disconnected for inventory. Review the external-power jumper position before drive testing. USB can supply DXL in some configurations. Measure at the DXL connector under dummy load for each source combination. The white three-pin TTL ports take the XL430 leads. [OpenRB manual](https://emanual.robotis.com/docs/en/parts/controller/openrb-150/) |
| W13 servo power | K1 NO → head fuse → LM2596 IN+. Drive return → IN−. Verify the terminals on the chosen module. OUT+ → both servo supply leads, OUT− → both servo returns. Reference the OpenRB signals to that ground. Keep the regulated positive separate from Pi and OpenRB logic rails. |
| W14/W15 servo signals | Proposed OpenRB side-header **D5 pan, D6 tilt**. Verify firmware timer use, 3.3 V signal acceptance and mechanical endpoints. Typical MG90S colors are orange signal, red power, brown ground. Check the actual leads. A board reported as “PCA9865” is an optional Pi bench controller if its marking confirms a PCA9685 servo breakout. Use 3.3 V logic, shared ground and E06 output to its servo V+ rail. [Breakout pinout](https://learn.adafruit.com/16-channel-pwm-servo-driver/pinouts) |
| IMU | First bench interface on Pi 5: 3.3 V (physical pin 1) → breakout VIN/QT power, ground (pin 6) → GND, GPIO2/SDA1 (pin 3) → SDA, GPIO3/SCL1 (pin 5) → SCL. Default I²C mode and address 0x4A; check mode straps and address on the unit. WM8960 also uses I²C1 (codec 0x1A). Verify HAT access, shared pull-ups, stable reports and resets before fixing the installed harness. BNO08x I²C timing has known compatibility limits. If unreliable, record the failure and qualify a supported alternate bus with its specified straps and wiring. [Adafruit pinout](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/pinouts) · [Pi wiring and test](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/python-circuitpython) |
| W09–W11 LiDAR, camera and audio | Camera Module 3 → Pi 5 CAM/DISP via 15-to-22-pin camera cable. WM8960 → Pi header for 5 V, ground, I²C and I²S. Scanner → identified A1 interface PCB → USB → Pi. Keep cables clear of the pan sweep, scanner and tracks. |

W01 is the fused battery feed to K1 COM. W03 feeds the coil through its fuse and normally closed stop contact. W04 is controller enable and W05 is the second stop contact for controller feedback. Both GPIO assignments await the reviewed OpenRB schematic and firmware. W16 is reserved for optional cooling once the actual thermal load and power source are known.

## Size and qualify the servo supply

Check the actual LM2596 module and its components for an input rating covering a full 3S pack (12.6 V). At the nominal bench input of 11.1 V, 5 V × 2 A is 10 W of output, about 1.06 A input at an assumed 85% efficiency. The **2 A figure is a combined design allowance**. Measure startup and simultaneous motion at the servo connectors. The regulator IC's rating alone does not establish the assembled module's continuous output or cooling. [TI LM2596](https://www.ti.com/product/LM2596)

The XL430's published operating range is 6.5–12.0 V. Test first on a current-limited 11.1 V bench source. Resolve the drive-side voltage at a fully charged 12.6 V before using the pack with motors. E06 regulates only the camera servo branch. [XL430 specifications](https://emanual.robotis.com/docs/en/dxl/x/xl430-w250/)

## Stop and release conditions

Pressing the stop must physically interrupt K1 coil power and remove power from **both** actuator branches while preserving compute. The proposed relay has separate coil supply and enable. Use a second stop contact for controller feedback and a hardware-default-off enable. The pin assignments, coil behavior and reviewed OpenRB firmware must be recorded before combined powered tests. Verify command expiry, host loss, reset and deliberate rearm under dummy load. No approved Skala motion/stop firmware for OpenRB or qualified BNO085 ROS publisher was identified in the repository.

Print fit, sensor data, cutoff behavior and mobile operation each have their own evidence. Record pass/fail at the corresponding [v2 commissioning gate](commissioning-v2.md). A Pi boot, successful USB enumeration or firmware upload alone closes none of the motion gates.

## Open interfaces referenced by the parts list

| ID | Evidence needed |
| --- | --- |
| H01 / H02 | Pi 5 HAT and cooler clearance; scanner/interface identification, retention and cable clearance. |
| H03 / H04 | Actual servo fit, sweep, signals and 5 V load; compute-source retention and loaded Pi 5 behavior. |
| H05 / H06 | Enclosure, relay/enable, fuses, terminals and stopping both rails; full-charge voltage and USB backfeed. |
| H07 / H08 | Identified firmware and verified controller, IMU and servo interfaces; combined power, heat and audio measurements. |
| H09 / H10 | Serviceable installed wiring and physical fit, then loaded chassis, stop and moving-capture evidence. |
