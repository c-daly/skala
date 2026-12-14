# Skala v2 hardware and wiring

Updated 2026-12-13. Use this wiring plan with the [v2 assembly guide](assembly-v2.md), [bill of materials](bom-v2.md) and [commissioning procedure](commissioning-v2.md). The Raspberry Pi 5 commands the two camera servos through a servo controller; the OpenRB-150 controls the two XL430-W250-T track motors. The separate Adafruit 4754 BNO085 measures body motion. The servo controller is confirmed as PCA9685. The TalentCell's combined Pi and servo capacity has not been established under load.

## Where the parts go

| Part | Position and service access |
| --- | --- |
| Pi 5 and WM8960 | Centered R2 adapter, USB sockets to robot left. Leave access to the CSI latch and microSD before fitting the HAT and LiDAR bridge. |
| OpenRB-150 | On the two left 12 mm standoffs of the rear board group. USB-C faces rear, power terminal forward. The available M2 screw stopped at the bare PCB. Measure the corners and select retention before installing. |
| BNO085 | On the separate right-hand plate with the arrow forward. Move the front-right standoff five 8 mm grid spaces rearward. Photograph the board's orientation for the axis test. |
| B1 drive battery and B2 compute supply | The original ROBOTIS pack died. The [lengthwise trial](lengthwise-batteries.md) puts the replacement 3S XT60 B1 on the raised tray and the TalentCell PB030201-35 B2 on the lower sled at X=−141..+21 mm and Y=−42..+42 mm. The TalentCell overhangs the chassis by 41 mm at the rear. Both have low guards and removable straps. The new main-deck underside is Z=75 mm. Case sizes, plugs, cable paths, retention and loaded deflection need physical qualification before mobile use. Use a Pi 5-compatible bench supply for initial compute checks. |
| E03 actuator switch, E05 fuses | For bench work use the supply's output switch. On the mobile chassis put the actuator switch within reach from outside the tracks. Trial-fit the covered fuses with the deck seated. |
| E06 servo controller | A [slotted trial plate](pca9685-mount-trial.md) uses two existing lower-chassis holes. Check the actual board's four-hole pattern, connector orientation, deck clearance and access before mounting. Leave full pan-sweep slack in the tilt lead. |

## Power and signal connections

```mermaid
flowchart LR
  B2["TalentCell USB-C 5 V output; qualify load"] -->|"USB-C"| PI["Pi 5"]
  PI -->|"5 V header, only if combined load passes"| CTRL["PCA9685 servo controller V+"]
  PI -. "3.3 V logic, I²C, ground" .-> CTRL
  PI -->|"CSI / header / USB"| S["Camera / audio HAT / LiDAR adapter"]
  PI -. "3.3 V I²C bench path" .-> IMU["Adafruit BNO085"]
  PI -. "USB data; check VBUS behavior" .-> RB["OpenRB-150"]
  B1["Replacement 3S XT60 pack; verify actual label"] --> F0["Main fuse near B1 positive"]
  F0 --> SW["Reachable DC on/off switch"]
  SW --> FD["Drive fuse"] --> RB
  RB -->|"DXL TTL"| XL["Left and right XL430"]
  CTRL -->|"Three-pin outputs"| HEAD["Pan and tilt servos"]
```

The original ROBOTIS battery died. W01 is planned for the replacement [3S XT60 pack identified by ASIN B0FVMC8CLC](https://www.amazon.com/dp/B0FVMC8CLC). Use a matching polarized XT60 pigtail on its **main** power plug, not the balance lead. Battery positive passes through the main fuse and switch to the drive fuse and OpenRB VIN; battery negative returns to OpenRB GND. The physical harness remains to be built and checked against the actual pack. The 5 V supply is a separate power path. For a drive bench test, the current-limited supply and its output switch take the place of the drive battery and panel switch.

| Interface | Endpoints and checks |
| --- | --- |
| W12 Pi power | TalentCell PB030201-35 USB-C output to Pi USB-C. The manufacturer lists 5 V/5 A, but the pack, cable, Pi and two moving servos must pass a combined loaded test. Record voltage, current, throttle flags and USB startup with the HAT, camera and scanner attached. Confirm the actual cable and negotiation support the needed current. [TalentCell specifications](https://www.yabopower.com/empowering-modern-mobility-introducing-the-new-12v-7000mah-lithium-ion-battery-pack) · [Pi power documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#power-supply) |
| W02, W06/W07, W08 OpenRB and drives | Switched positive → drive fuse → OpenRB VIN. Drive return → OpenRB ground. Check polarity and select the external DXL supply on the actual board. USB can energize DXL in some jumper configurations. Verify the loaded DXL rail drops with USB still attached. The white three-pin TTL ports take the XL430 leads. [OpenRB manual](https://emanual.robotis.com/docs/en/parts/controller/openrb-150/) |
| W13 servo supply and controller | The intended single-cable path is B2 USB-C → Pi; Pi **5 V header pin** → reachable servo cutoff → controller **V+**; Pi ground → controller ground. Pi **3.3 V** → controller **VCC** logic pin; Pi GPIO2/SDA1 (pin 3) → SDA; GPIO3/SCL1 (pin 5) → SCL. Verify the actual header access, cable and board pin labels. This shared Pi/servo power path is a bench candidate pending loaded current and reset checks; never put 5 V on Pi 3.3 V or a GPIO signal pin. [PCA9685 pinout](https://learn.adafruit.com/16-channel-pwm-servo-driver/pinouts) |
| W14/W15 servo outputs | Plug pan in fixed P13 into controller channel 0 and tilt on rotating P14 into channel 1, after checking each board's signal/positive/ground order against each servo plug. Leave tilt-lead slack for the full pan sweep; keep the camera ribbon separate. Record the actual channel map and connector orientation. [PCA9685 pinout](https://learn.adafruit.com/16-channel-pwm-servo-driver/pinouts) · [commissioning steps](commissioning-v2.md#g3--identify-and-move-one-actuator-at-a-time) |
| IMU | First bench interface on Pi 5: 3.3 V (physical pin 1) → breakout VIN/QT power, ground (pin 6) → GND, GPIO2/SDA1 (pin 3) → SDA, GPIO3/SCL1 (pin 5) → SCL. Default I²C mode and address 0x4A; check mode straps and address on the unit. WM8960 also uses I²C1 (codec 0x1A). Verify HAT access, shared pull-ups, stable reports and resets before fixing the installed harness. BNO08x I²C timing has known compatibility limits. If unreliable, record the failure and qualify a supported alternate bus with its specified straps and wiring. [Adafruit pinout](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/pinouts) · [Pi wiring and test](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/python-circuitpython) |
| W09–W11 LiDAR, camera and audio | Camera Module 3 → Pi 5 CAM/DISP via 15-to-22-pin camera cable. WM8960 → Pi header for 5 V, ground, I²C and I²S. Scanner → identified A1 interface PCB → USB → Pi. Keep cables clear of the pan sweep, scanner and tracks. |

W03–W05 belonged to the earlier relay design. The manual-switch harness uses W01 and W02 for actuator distribution. W16 is reserved for optional cooling.

The controller is confirmed as PCA9685; check its individual terminal labels and output-pin orientation before wiring.

## Size and qualify the servo supply

Measure voltage at the Pi and at controller V+ during simultaneous servo startup and motion with the Pi's camera, audio and scanner active. The listed TalentCell USB-C 5 V/5 A rating is not a measured combined-system result. The previous 2 A servo allowance remains a test load, not a measured demand. The proposed Pi 5 V header feed to V+ must pass a loaded test; the Pi 3.3 V and GPIO signal pins cannot supply servo power. [Pi 5 power requirements](https://www.raspberrypi.com/documentation/computers/getting-started.html) · [PCA9685 servo power](https://learn.adafruit.com/16-channel-pwm-servo-driver/hooking-it-up)

The XL430's published operating range is 6.5–12.0 V. Test first on a current-limited 11.1 V bench source. The replacement 3S pack can reach 12.6 V fully charged; select and qualify drive-side voltage conditioning before connecting that pack to the XL430s. [XL430 specifications](https://emanual.robotis.com/docs/en/dxl/x/xl430-w250/)

## Stop and release conditions

The drive switch disconnects the XL430 supply while Pi recording continues. The Pi 5 V header feed to servo V+ needs a reachable inline cutoff so the servos can be de-energized while the Pi remains on. Check both at their connectors. Select a drive switch with a DC make/break rating covering the highest pack voltage (12.6 V) and drive startup surge. A switch already on hand can serve if its rating and fit match.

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
