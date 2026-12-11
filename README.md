# Skala

Skala is a two-track research robot with a Raspberry Pi 5, OpenRB-150 motor controller, Adafruit BNO085 IMU, camera, stereo microphones and LiDAR. A PCA9685 board connects the two camera servos to the Pi; the OpenRB drives the XL430s over DYNAMIXEL TTL. The owned 5 V/3 A bank still needs a combined Pi and servo load check.

## Current progress

Updated 2026-12-11. The tracks have been assembled and turned by hand. The Pi 5 booted Noble/Jazzy with peripherals disconnected. The available M2 screw stopped at the bare OpenRB board. The BNO085 mounting orientation, readout and body axes, loaded 5 V supply, manual actuator cutoff and powered motion await physical verification. The proposed under-deck electronics tray overlaps the camera base and has no released print.

| Workstream | Established so far | Next evidence or unresolved work |
| --- | --- | --- |
| Workstation ROS and simulation | Jazzy/Noble with Gazebo Harmonic, RViz, SLAM Toolbox, Foxglove telemetry and MCAP recording. Current CAD drives in a multi-room world and produces a LiDAR map; WASD and gamepad controls are available | Run the [SLAM demonstration](docs/simulation/skala-slam.md). Physical controller matching, telemetry calibration and direct Pi-to-container ROS networking remain separate work; ROS discovery is limited to the container |
| Exterior shell | First side-cover, cut-back cheek and mounting-bracket CAD; updated black-and-red [concept](docs/design/exterior-shell-concept.md) | Review and fit the [first printed set](docs/design/shell-first-fit.md). Roof/rear/nose trim, vents and physical qualification remain |
| Future articulation | Budget DIY BLDC, integrated brushless and aspirational Dynamixel routes are compared; two-pitch stages remain possible | No powered joint is selected or qualified. See [later leg options](docs/design/physical-design-spec.md#later-powered-flippers) before purchasing or printing joint parts |

## Next workshop session

Start with the [v2 assembly guide](docs/assembly/assembly-v2.md), [hardware and wiring](docs/assembly/hardware-v2.md) and [parts list](docs/assembly/bom-v2.md). Follow [v2 commissioning](docs/assembly/commissioning-v2.md) for the Pi and sensor checks, PCA9685 and 5 V load checks, independent cutoffs and raised-track checks. The [handoff](HANDOFF.md) records the immediate fit issue and the [Pi 5 audit](docs/assembly/pi5-migration-audit-2026-12-01.md) records the latest compute migration evidence.

## Find the useful information

| Need | Maintained document |
| --- | --- |
| Assemble or resume construction and see the assembled robot | [Illustrated assembly guide](docs/assembly/assembly-v2.md) |
| Connect the PCA9685 and pan/tilt servos | [Servo controller wiring](docs/assembly/assembly-v2.md#111-connect-the-camera-servo-controller) |
| Fit the current Pi and sensor deck | [Sensor deck assembly](docs/assembly/assembly-v2.md#9-fit-camera-audio-and-lidar) |
| Plan the exterior shell and service access | [Selected shell concept and panel plan](docs/design/exterior-shell-concept.md) |
| Identify what is owned, required or still awaiting selection | [BOM](docs/assembly/bom-v2.md) |
| Wire power and signals; locate unresolved decisions | [Wiring and release conditions](docs/assembly/hardware-v2.md#stop-and-release-conditions) |
| Distinguish tested geometry from physical qualification | [Build review and receipts](docs/assembly/p0-build-review.md) |
| Generate or find print files and understand legacy parts | [CAD workflow](cad/README.md) |
| Understand structure, stages and future joint tradeoffs | [Physical design](docs/design/physical-design-spec.md) and [actuator register](cad/actuator_options.json) |
| Run the commissioning tests (G0 backup/inventory, G1 sensors) | [Commissioning procedures](docs/assembly/commissioning-v2.md) |
| Open or rebuild the workstation ROS 2 environment | [Jazzy Docker setup and local checks](docs/assembly/ros2-workstation-docker.md) |
| Configure the Pi and connect physical robot telemetry to Foxglove | [Robot connection guide](docs/assembly/telemetry-v2.md) |
| See Skala driving and building a map; use WASD or a controller | [Skala SLAM simulation and calibration](docs/simulation/skala-slam.md) |
| Configure control and research interfaces | [Controller and IMU wiring](docs/assembly/hardware-v2.md), [Talos contract](docs/design/talos-capability-manifest.md) |
| Plan later audio/cognition integration | [Audio handoff](docs/research/2026-10-25-audio-memory-handoff.md) and [shared research programme](../vault/20-areas/research/Cognition%20and%20Embodiment.md) |
| Choose print materials/settings | [Filament guide](docs/design/filament-guide-adventurer-5m-pro.md) |

## Document versions

The [v1 assembly](docs/assembly/p0-assembly.md) and [v1 commissioning procedures](docs/assembly/commissioning-procedures.md) are deprecated. Their original paths retain the build and recovery records. Current workshop and vault navigation use v2.

## Build sources

`cad/build.py` runs both current exporters: **nine lower/board fit articles and eight sensor-mount fit articles**, with STEP/STL files in `cad/out/step/` and `cad/out/stl/`. `cad/print_parts.json` and `cad/sensor_parts.json` map names and guide/BOM IDs to filenames. Export receipts record hashes and mesh checks; retained chassis/deck/spacer files are identified separately. The normal build excludes the superseded articulated design, which requires explicit `--legacy`.

The build also exports the rear-exit P13 and the top-loading P14 with its crossbar. To regenerate just the new pan base, run `uv run cad/camera_pan_base_rear_exit.py`. Use the v2 BOM for the separately exported Pi R2, LiDAR forward20 and controller/IMU plates. From the repository root:

```sh
uv sync
uv run cad/build.py
```

The archived v1 [OpenCR bench sketch](firmware/opencr_reflex/opencr_button_bench/opencr_button_bench.ino) lives with the controller firmware. Its historical [Pi USB client](software/talos/opencr_usb.py) lives with the Talos body software. The [stationary sensor test](scripts/test_stationary_sensors.sh) lives with the other commissioning scripts.

To refresh the workshop guides and their linked assets in the existing vaults, run `python3 scripts/sync_vault_docs.py --workshop-v2 --stage STAGING_DIRECTORY --vault PRIMARY_VAULT --vault VIEWING_VAULT`, review the staged files, then run the same script with `--stage STAGING_DIRECTORY --apply`. The complete CAD and simulation evidence export has its own source-hash checks.
