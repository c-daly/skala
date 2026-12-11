# Skala v2 hardware and wiring

Updated 2026-12-09. Use this wiring plan with the [v2 assembly guide](assembly-v2.md), [bill of materials](bom-v2.md) and [commissioning procedure](commissioning-v2.md). The compute board is a Raspberry Pi 5. The OpenRB-150 controls the two XL430-W250-T track motors. The separate Adafruit 4754 BNO085 measures body motion. One LM2596 module is the bench candidate for the two camera servos.

## Where the parts go

| Part | Position and service access |
| --- | --- |
| Pi 5 and WM8960 | Centered R2 adapter, USB sockets to robot left. Leave access to the CSI latch and microSD before fitting the HAT and LiDAR bridge. |
| OpenRB-150 | On the two left 12 mm standoffs of the rear board group. USB-C faces rear, power terminal forward. The available M2 screw stopped at the bare PCB. Measure the corners and select retention before installing. |
| BNO085 | On the separate right-hand plate with the arrow forward. Move the front-right standoff five 8 mm grid spaces rearward. Photograph the board's orientation for the axis test. |
| B1 drive battery and B2 compute supply | The original ROBOTIS pack died. Trial-fit the replacement 3S XT60 pack across the centre bay; check its actual dimensions, strap and connector clearance before using it. The rear bay is proposed for an owned USB bank after its connector, retention and Pi 5 load checks. Use a Pi 5-compatible bench supply for initial compute checks. |
| E03 actuator switch, E05 fuses | For bench work use the supply's output switch. On the mobile chassis put the actuator switch within reach from outside the tracks. Trial-fit the covered fuses with the deck seated. |
| E06 LM2596 | On the [43 × 21 mm trial plate and two printed spacers](assembly-v2.md#111-install-the-lm2596-buck-converter) on the lower chassis between the drive battery and P13, conditional on the actual board fitting the slotted pads. The short pan lead exits P13 toward this bay. Position the mating harness plug within slack reach and check the battery strap and terminal access. [Deck-off placement drawing](figures/v2-lm2596-placement.svg) |

## Power and signal connections

```mermaid
flowchart LR
  B2["Compute supply"] -->|"USB-C"| PI["Pi 5"]
  PI -->|"CSI / header / USB"| S["Camera / audio HAT / LiDAR adapter"]
  PI -. "3.3 V I²C bench path" .-> IMU["Adafruit BNO085"]
  PI -. "USB data; check VBUS behavior" .-> RB["OpenRB-150"]
  B1["Replacement 3S XT60 pack; verify actual label"] --> F0["Main fuse near B1 positive"]
  F0 --> SW["Reachable DC on/off switch"]
  SW --> FD["Drive fuse"] --> RB
  SW --> FH["Head fuse"] --> BUCK["LM2596 set to 5.0 V"]
  RB -->|"DXL TTL"| XL["Left and right XL430"]
  RB -. "Two position signals" .-> HEAD["Pan and tilt servos"]
  BUCK -->|"Servo power"| HEAD
```

The original ROBOTIS battery died. W01 is planned for the replacement [3S XT60 pack identified by ASIN B0FVMC8CLC](https://www.amazon.com/dp/B0FVMC8CLC). Use a matching polarized XT60 pigtail on its **main** power plug, not the balance lead. It carries battery positive through the main fuse and switch to the two branch fuses; battery negative returns to OpenRB GND and LM2596 IN−. The physical harness remains to be built and checked against the actual pack. Label both ends with the pack disconnected. For a bench test, the current-limited supply and its output switch take the place of the battery and panel switch.

| Interface | Endpoints and checks |
| --- | --- |
| W12 Pi power | B2 to Pi USB-C. An owned 5 V/3 A bank is a trial candidate. Pi 5 peripheral current allowance depends on the supply. Record loaded voltage, throttle flags and USB startup with the HAT, camera and scanner attached. [Pi power documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply) |
| W02, W06/W07, W08 OpenRB and drives | Switched positive → drive fuse → OpenRB VIN. Drive return → OpenRB ground. Check polarity and select the external DXL supply on the actual board. USB can energize DXL in some jumper configurations. Verify the loaded DXL rail drops with USB still attached. The white three-pin TTL ports take the XL430 leads. [OpenRB manual](https://emanual.robotis.com/docs/en/parts/controller/openrb-150/) |
| W13 servo power | Switched positive → head fuse → LM2596 IN+. Drive return → IN−. With power off, split OUT+ to the **red supply pin on each verified servo plug** and OUT− to each **brown return pin**. Join OUT− to an OpenRB GND pin as the signal reference. Measure +5.0 V and correct polarity **at both unplugged servo connectors** before connecting either servo. The OpenRB 5 V pin and DYNAMIXEL ports do not feed these servos. [LM2596 installation](assembly-v2.md#111-install-the-lm2596-buck-converter) |
| W14/W15 servo signals | Pan servo in fixed P13: its verified orange signal lead → proposed OpenRB side-header **D5**. Tilt servo on rotating P14: its verified orange signal lead → proposed **D6**, with slack for the full qualified pan sweep. Route both signals apart from the motor power leads and keep the camera CSI ribbon separate. The OpenRB I/O is 3.3 V; D5/D6 are listed PWM-capable, but actual servo recognition of a 3.3 V pulse and firmware timer use need testing. Do not put the buck's 5 V output on either signal pin. Typical MG90S colors are orange signal, red power, brown ground; confirm the actual leads and connector orientation. [OpenRB pin specifications](https://emanual.robotis.com/docs/en/parts/controller/openrb-150/) · [MG90S wiring and pulse diagram](https://components101.com/sites/default/files/component_datasheet/MG90S-Datasheet.pdf#page=2) · [commissioning steps](commissioning-v2.md#g3--identify-and-move-one-actuator-at-a-time) |
| IMU | First bench interface on Pi 5: 3.3 V (physical pin 1) → breakout VIN/QT power, ground (pin 6) → GND, GPIO2/SDA1 (pin 3) → SDA, GPIO3/SCL1 (pin 5) → SCL. Default I²C mode and address 0x4A; check mode straps and address on the unit. WM8960 also uses I²C1 (codec 0x1A). Verify HAT access, shared pull-ups, stable reports and resets before fixing the installed harness. BNO08x I²C timing has known compatibility limits. If unreliable, record the failure and qualify a supported alternate bus with its specified straps and wiring. [Adafruit pinout](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/pinouts) · [Pi wiring and test](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/python-circuitpython) |
| W09–W11 LiDAR, camera and audio | Camera Module 3 → Pi 5 CAM/DISP via 15-to-22-pin camera cable. WM8960 → Pi header for 5 V, ground, I²C and I²S. Scanner → identified A1 interface PCB → USB → Pi. Keep cables clear of the pan sweep, scanner and tracks. |

W03–W05 belonged to the earlier relay design. The manual-switch harness uses W01 and W02 for actuator distribution. W16 is reserved for optional cooling.

A board reported as “PCA9865” remains an optional Pi bench controller only if its marking confirms a PCA9685 servo breakout. If used, supply its logic at 3.3 V, join its ground to E06 OUT− and feed its servo V+ from E06 OUT+; qualify that alternate signal path separately from OpenRB D5/D6. [Breakout pinout](https://learn.adafruit.com/16-channel-pwm-servo-driver/pinouts)

## Size and qualify the servo supply

Check the actual LM2596 module and its components for an input rating covering a full 3S pack (12.6 V). At the nominal bench input of 11.1 V, 5 V × 2 A is 10 W of output, about 1.06 A input at an assumed 85% efficiency. The **2 A figure is a combined design allowance**. Measure startup and simultaneous motion at the servo connectors. The regulator IC's rating alone does not establish the assembled module's continuous output or cooling. [TI LM2596](https://www.ti.com/product/LM2596)

The XL430's published operating range is 6.5–12.0 V. Test first on a current-limited 11.1 V bench source. The replacement 3S pack can reach 12.6 V fully charged; select and qualify drive-side voltage conditioning before connecting that pack to the XL430s. E06 regulates only the camera servo branch. [XL430 specifications](https://emanual.robotis.com/docs/en/dxl/x/xl430-w250/)

## Stop and release conditions

Switching off actuator power should turn off both the XL430 supply and the servo 5 V rail while the Pi continues recording. Check at the connectors with Pi USB attached. Select a maintained switch with a DC make/break rating covering the highest pack voltage (12.6 V) and the combined load and startup surge. A switch already on hand can serve if its rating and fit match. A future mushroom-button/relay circuit is optional.

For raised-track tests, identify the OpenRB motion firmware and verify zero motion at startup, command expiry on link loss and a fresh command after reconnect. The current Skala software has no qualified OpenRB motion implementation or BNO085 ROS publisher.

Print fit, sensor data, cutoff behavior and mobile operation each have their own evidence. Record pass/fail at the corresponding [v2 commissioning gate](commissioning-v2.md). A Pi boot, successful USB enumeration or firmware upload alone closes none of the motion gates.

## Open interfaces referenced by the parts list

| ID | Evidence needed |
| --- | --- |
| H01 / H02 | Pi 5 HAT and cooler clearance; scanner/interface identification, retention and cable clearance. |
| H03 / H04 | Actual servo fit, sweep, signals and 5 V load; compute-source retention and loaded Pi 5 behavior. |
| H05 / H06 | Switch rating and access, fuses and insulated terminals, both actuator rails off with USB attached, full-charge drive voltage. |
| H07 / H08 | Identified firmware and verified controller, IMU and servo interfaces; combined power, heat and audio measurements. |
| H09 / H10 | Serviceable installed wiring and physical fit, then loaded chassis, stop and moving-capture evidence. |
