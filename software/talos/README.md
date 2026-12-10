# talos (body layer) — archived opencr integration instructions

**Archived OpenCR integration instructions.** For the Pi 5 / OpenRB-150 / BNO085 / LM2596 build use [Current Pi telemetry](../../docs/assembly/telemetry-v2.md). The material below is retained for the hardware revision and test history it describes.

**Hardware change, 2026-12-08.** OpenRB is selected for the motors and the Adafruit BNO085 for inertial sensing. The existing serial client and IMU publisher target the former OpenCR. The `opencr_imu` frame and the saved bias/scale values belong to that board. [Controller and IMU decision](../../docs/assembly/hardware-v2.md)

Updated 2026-12-01.

Body driver and recorder work for the Raspberry Pi 5, using the retained Ubuntu Noble/ROS 2 Jazzy SD card. See the [Pi 5 migration audit](../../docs/assembly/pi5-migration-audit-2026-12-01.md). The [OpenCR USB client](opencr_usb.py) is the first driver component and talks directly to the [D7 bench firmware](../../firmware/opencr_reflex/README.md#d7-output-bench-check).

The commands below describe the historical USB bench setup. Current OpenCR firmware uses a separately powered UART connection through DTECH; its Pi device path and integration still need qualification. Do not connect the damaged OpenCR USB port. With relay and motors disconnected, the original bench commands were:

```sh
/usr/bin/python3 software/talos/opencr_usb.py status
/usr/bin/python3 software/talos/opencr_usb.py hold --seconds 2
```

Use the system Python with `python3-serial`. The client uses the ROBOTIS link under `/dev/serial/by-id/`; `--port` before the subcommand selects a specific device. `status` reads the board. `hold` requires an explicit duration, closed D8, and a clear latch. It sends keepalives while armed and requests disarm when finished. A Pi bench test confirmed that killing the client while armed left the board disarmed and latched when the client reopened USB. On this bench firmware, close D8 and press SW2 to acknowledge the stop before a new arm request.

The [S1 system plan](../../docs/assembly/s1-system-plan.md#software-and-data-endpoint) defines device qualification, local teleop, bounded capture queues, clock/gap handling, recording and fault behavior through the complete fixed-track platform. Implement against the [Talos capability contract](../../docs/design/talos-capability-manifest.md); publish only exercised hardware. Camera Module 3 Standard is the owned CAD baseline, but substitution is allowed after a mounting/power/driver review. Use the owned WM8960 stereo microphones and identified A1/interface. Stationary capture precedes mobile integration; Sophia/Cliste connection follows replayable local episodes.

The separate [workstation Docker environment](../../docs/assembly/ros2-workstation-docker.md) supplies Jazzy tools, RViz and rosbag2. The [Skala simulation](../../docs/simulation/skala-slam.md) adds the current CAD, Gazebo physics/sensors, LiDAR SLAM and local WASD/gamepad controls. Its GUI and local operation have been exercised; direct ROS communication between the container and Pi remains untested. It provides a place to develop against simulated data and later refine estimates from telemetry. It does not implement this Pi body layer or start physical device drivers.

The [robot connection guide](../../docs/assembly/robot-connection.md) supplies a native Pi environment, Foxglove viewing profile and optional bridge service under `config/robot/`, with launcher `scripts/skala-robot-bridge`. Windows reaches the bridge through SSH. These are telemetry connection tools; they do not implement this directory's hardware driver or controller requirements.

The [audio memory handoff](../../docs/research/2026-10-25-audio-memory-handoff.md)
records future capture-clock, gap, buffering and restart requirements drawn from
Cliste's experiments. Reuse the maintained Cliste encoder/memory and the
device-independent LOGOS Talos interfaces when that integration is undertaken.
