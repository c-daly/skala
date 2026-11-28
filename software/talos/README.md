# talos (body layer)

Updated 2026-11-27.

Body driver and recorder work for the Raspberry Pi 4B. The Pi bench now runs ROS 2 Jazzy. The [OpenCR USB client](opencr_usb.py) is the first driver component and talks directly to the [D7 bench firmware](../../firmware/opencr_reflex/README.md#d7-output-bench-check).

On the Pi, with USB power only and the relay, battery, and motors disconnected, run:

```sh
/usr/bin/python3 software/talos/opencr_usb.py status
/usr/bin/python3 software/talos/opencr_usb.py hold --seconds 2
```

Use the system Python with `python3-serial`. The client uses the ROBOTIS link under `/dev/serial/by-id/`; `--port` before the subcommand selects a specific device. `status` reads the board. `hold` requires an explicit duration, closed D8, and a clear latch. It sends keepalives while armed and requests disarm when finished. A Pi bench test confirmed that killing the client while armed left the board disarmed and latched when the client reopened USB. On this bench firmware, close D8 and press SW2 to acknowledge the stop before a new arm request.

The [S1 system plan](../../docs/assembly/s1-system-plan.md#software-and-data-endpoint) defines device qualification, local teleop, bounded capture queues, clock/gap handling, recording and fault behavior through the complete fixed-track platform. Implement against the [Talos capability contract](../../docs/design/talos-capability-manifest.md); publish only exercised hardware. Camera Module 3 Standard is the owned CAD baseline, but substitution is allowed after a mounting/power/driver review. Use the owned WM8960 stereo microphones and identified A1/interface. Stationary capture precedes mobile integration; Sophia/Cliste connection follows replayable local episodes.

The separate [workstation Docker environment](../../docs/assembly/ros2-workstation-docker.md) supplies Jazzy tools, RViz and rosbag2. The [Skala simulation](../../docs/simulation/skala-slam.md) adds the current CAD, Gazebo physics/sensors, LiDAR SLAM and local WASD/gamepad controls. Its GUI and local operation have been exercised; Pi communication remains untested. It provides a place to develop against simulated data and later refine estimates from telemetry. It does not implement this Pi body layer or start physical device drivers.

The [robot connection guide](../../docs/assembly/robot-connection.md) supplies a native Pi environment, Foxglove viewing profile and optional bridge service under `config/robot/`, with launcher `scripts/skala-robot-bridge`. Windows reaches the bridge through SSH. These are telemetry connection tools; they do not implement this directory's hardware driver or controller requirements.

The [audio memory handoff](../../docs/research/2026-10-25-audio-memory-handoff.md)
records future capture-clock, gap, buffering and restart requirements drawn from
Cliste's experiments. Reuse the maintained Cliste encoder/memory and the
device-independent LOGOS Talos interfaces when that integration is undertaken.
