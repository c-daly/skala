# Skala

Skala is a two-fixed-track research robot with a Raspberry Pi 5, camera, stereo microphone input and LiDAR. **The OpenCR failed. Skala will use one ROBOTIS OpenRB for the track motors and one Adafruit BNO085 breakout for orientation and inertial sensing.** See the [December 8 hardware decision](docs/assembly/s1-system-plan.md#motor-controller-and-imu-change). Four articulated tracked legs and stair climbing remain later development goals.

This is the project starting point. In the vault, open **10-projects/skala/Skala** for this progress view and vault-local links to the instructions, drawings and print files. The repository maintains the build sources and exports the reading copies. When decisions or corrections are recorded in the vault first, reconcile them into the corresponding repository documents before exporting again; the export does not import vault edits automatically.

## Current progress

Reviewed **2026-12-01**, including live Pi camera/LiDAR telemetry in Foxglove, the working local SLAM simulation with WASD/gamepad controls, first exterior-shell CAD and cut-back camera opening. The Pi's Noble/Jazzy installation is now observed. The last mechanical assembly report remains **2026-11-20**: the complete track mechanism is attached and moves by hand, the motors have not been run on Skala, and the sensor mounts are printed. The OpenCR/Pi adapters were not yet on the deck, and the deck was not yet on the chassis. Individual assembly checks have not yet been recorded. **No physical Skala powered-driving, qualified multi-sensor recording or autonomy result is recorded.**

| Workstream | Established so far | Next evidence or unresolved work |
| --- | --- | --- |
| Lower structure | Current R2 carrier, two brackets per track and capped 626 idler have CAD/export checks. Chassis, deck and plain hub spacers are retained. Track mechanism physically assembled and working by hand (reported) | Confirm installed revisions, hub retention/free rotation, track tension and bracket fastening using the [guide](docs/assembly/p0-assembly.md). Loaded strength and steering remain unqualified |
| Upper assembly | Deck/OpenCR/Pi adapters and P11–P17 sensor-mount candidates are modeled and exported; audit receipts are linked in the [build review](docs/assembly/p0-build-review.md). Sensor mounts printed; adapters not yet on the deck | Match owned HAT seating, A1/interface revision, servo horns and flexible camera ribbon; complete removable assembly. CAD checks do not certify the physical build |
| Power and wiring | An owned compute bank and LB-012 drive battery are planned. WM8960 draws power through the Pi header | Verify the OpenRB supply, stop circuit and harness before drive testing. [Power and harness plan](docs/assembly/s1-system-plan.md) |
| Software on the hardware | Pi 5 runs the retained Noble/Jazzy SD card. [Migration audit](docs/assembly/pi5-migration-audit-2026-12-01.md) found missing onboard wireless firmware and corrected the Pi 4-only camera launcher. Foxglove remains active | Complete wireless repair and requalify disconnected camera, audio and LiDAR on Pi 5. Earlier Pi 4 capture results do not qualify the replacement board |
| Physical robot software in this repository | The OpenCR bench firmware and Pi serial client exercised the previous board. The Pi IMU publisher reads its raw counts | Bring up OpenRB motor control and BNO085 telemetry. Replacement hardware has yet to be commissioned. [Pi software](software/talos/README.md) |
| Workstation ROS and simulation | Jazzy/Noble with Gazebo Harmonic, RViz, SLAM Toolbox, Foxglove telemetry and MCAP recording. Current CAD drives in a multi-room world and produces a LiDAR map; WASD and gamepad controls are available | Run the [SLAM demonstration](docs/simulation/skala-slam.md). Physical controller matching, telemetry calibration and direct Pi-to-container ROS networking remain separate work; ROS discovery is limited to the container |
| Commissioning and research | Replacement board selection and mount designs are recorded. Physical results for the OpenRB and BNO085 are pending. | Start with [unpowered fit and USB inventory](docs/assembly/commissioning-procedures.md#g03-fit-and-identify-the-replacement-boards), then run the independent IMU and cutoff checks before raised-track testing. |
| Exterior shell | First side-cover, cut-back cheek and mounting-bracket CAD; updated black-and-red [concept](docs/design/exterior-shell-concept.md) | Review and fit the [first printed set](docs/design/shell-first-fit.md). Roof/rear/nose trim, vents and physical qualification remain |
| Future articulation | Budget DIY BLDC, integrated brushless and aspirational Dynamixel routes are compared; two-pitch stages remain possible | No powered joint is selected or qualified. See [later leg options](docs/design/physical-design-spec.md#later-powered-flippers) before purchasing or printing joint parts |

## Current decisions

- **Reuse an owned compute power bank.** Several 5 V/3 A banks are available; no new bank or compute converter is a baseline purchase. The 2.85 A worksheet is an estimate, not proof that 3 A is inadequate. Select the actual bank by loaded behavior, fit and runtime.
- **Power paths.** The compute bank supplies the Pi over USB-C. The Pi connects to the WM8960 through its header, the camera through CSI and the A1 interface through USB. The planned drive and head supply is the LB-012. The OpenRB connection and stop circuit need verification.
- **Keep access during commissioning.** Secure each subassembly and leave the deck removable while checking power, drivers and sensors.
- **Qualify sensors after the software upgrade.** The Ubuntu and ROS distribution upgrades are reported complete. Use the [software compatibility checkpoint](docs/assembly/commissioning-procedures.md#before-final-assembly-software-compatibility-checkpoint) to record the installed versions and prove sensor capture before attaching the deck or committing the final sensor mounts.
- **Camera choice remains open.** Camera Module 3 Standard is the owned camera used by the current CAD. It may be substituted if that is more practical than resolving its software stack; review mounting, cabling, power and capture support before selecting a replacement. An OS change is not the only route to camera capture.
- **Use current part IDs and filenames.** R2 replaces the faulty carrier and uncapped idler design. P3 plus P8 provides the revised hub and cap. P9 was designed for OpenCR and P10 for the Pi 4. Check the available deck holes before choosing replacement mounts.
- **Finish the fixed-track platform first.** Floor-based audiovisual/LiDAR experiments are useful before powered legs or stairs. An optional fixed-camera bench experiment does not qualify the intended pan/tilt head.

## Next workshop session

Print one of each [replacement board mount](cad/review/openrb-bno085/README.md) for the OpenRB-150 and Adafruit BNO085. The fit guide shows the one P9 column to relocate and the board orientation.

1. Check the available deck holes and the access needed for board fasteners, cables and connectors with the deck off the chassis. The original [access-order diagram](docs/assembly/p0-assembly.md#fit-covered-fasteners-before-closing-access) shows which fasteners the old plates covered.
2. Back up the Pi SD card and record the OpenRB and BNO085 board markings, connector locations and mounting dimensions with drive power disconnected.
3. Record candidate power-bank model, output port and dimensions; test the selected bank/cable with the actual compute workload. Keep final battery retention and drive energization behind their named checks.
4. Qualify camera, WM8960 recording and the identified A1/interface individually, then together. Save samples and power/temperature observations.
5. Complete the power/stop and software checks before raised-track running, then finish installation and progress to floor tests. Record outcomes under the guide's gates; assembly progress alone does not close them.

## Find the useful information

| Need | Maintained document |
| --- | --- |
| Assemble or resume construction; identify holes, screws and parts | [Assembly guide](docs/assembly/p0-assembly.md) |
| See the intended upper assembly | [Sensor assembly and completed view](docs/assembly/p0-assembly.md#10-fit-audio-camera-and-lidar) |
| Plan the exterior shell and service access | [Selected shell concept and panel plan](docs/design/exterior-shell-concept.md) |
| Identify what is owned, required or still awaiting selection | [BOM](docs/assembly/p0-bom.md) |
| Wire power and signals; locate unresolved decisions | [System plan and H01–H10 register](docs/assembly/s1-system-plan.md#closure-register-and-effect-on-existing-parts) |
| Distinguish tested geometry from physical qualification | [Build review and receipts](docs/assembly/p0-build-review.md) |
| Generate or find print files and understand legacy parts | [CAD workflow](cad/README.md) |
| Understand structure, stages and future joint tradeoffs | [Physical design](docs/design/physical-design-spec.md) and [actuator register](cad/actuator_options.json) |
| Run the commissioning tests (G0 backup/inventory, G1 sensors) | [Commissioning procedures](docs/assembly/commissioning-procedures.md) |
| Open or rebuild the workstation ROS 2 environment | [Jazzy Docker setup and local checks](docs/assembly/ros2-workstation-docker.md) |
| Configure the Pi and connect physical robot telemetry to Foxglove | [Robot connection guide](docs/assembly/robot-connection.md) |
| See Skala driving and building a map; use WASD or a controller | [Skala SLAM simulation and calibration](docs/simulation/skala-slam.md) |
| Configure control and research interfaces | [Controller and IMU decision](docs/assembly/s1-system-plan.md#motor-controller-and-imu-change), [Pi software](software/talos/README.md), [Talos contract](docs/design/talos-capability-manifest.md) |
| Plan later audio/cognition integration | [Audio handoff](docs/research/2026-10-25-audio-memory-handoff.md) and [shared research programme](../vault/20-areas/research/Cognition%20and%20Embodiment.md) |
| Choose print materials/settings | [Filament guide](docs/design/filament-guide-adventurer-5m-pro.md) |

## Build sources

`cad/build.py` runs both current exporters: **nine lower/board fit articles and eight sensor-mount fit articles**, with STEP/STL files in `cad/out/step/` and `cad/out/stl/`. `cad/print_parts.json` and `cad/sensor_parts.json` map names and guide/BOM IDs to filenames. Export receipts record hashes and mesh checks; retained chassis/deck/spacer files are identified separately. The normal build excludes the superseded articulated design, which requires explicit `--legacy`.

From the repository root:

```sh
uv sync
uv run cad/build.py
```

The [OpenCR bench sketch](firmware/opencr_reflex/opencr_button_bench/opencr_button_bench.ino) lives with the controller firmware. The [Pi USB client](software/talos/opencr_usb.py) lives with the Talos body software. The [stationary sensor test](scripts/test_stationary_sensors.sh) lives with the other commissioning scripts.
