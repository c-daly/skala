# Skala body sessions

Skala owns a common body-session endpoint for simulation and physical drivers. The `skala_body.session.BodyServer` implementation uses the standard library and accepts a backend factory. Each backend describes its actual sensors, actuators and limits, acquires local command authority, supplies fresh observations and releases the lease at session end.

The simulator uses the existing guarded gym methods directly through `skala_sim.body_adapter.SimulatorBody`. The browser gym and its HTTP routes continue to provide operator controls and scene observation. The body endpoint exposes only the capability manifest, bounded movement and body-relative observations.

The server passes a nonblocking `disconnected()` check to the backend when it acquires a lease. The simulator checks it before refreshing a drive command. A detected TCP close, including a write-side shutdown, interrupts the pulse. The gym commands zero velocity and releases control. Any unconfirmed motion must be treated as uncertain. A silent network failure may leave the connection open, so the pulse limits, command guard and timeouts still apply. This behavior is qualified only in simulation.

## Simulator

The ordinary Skala gym launch can be used with its existing arguments. To enable the optional body session, include the common body package in the ROS workspace:

```bash
colcon build --base-paths /path/to/skala/software/skala_sim /path/to/skala/software/skala_body \
  --packages-select skala_sim skala_body --symlink-install
source install/setup.bash
ros2 launch skala_sim gym.launch.py scenario:=doorway rate:=1 body_port:=18821
```

For local development, the existing launcher also accepts `scripts/skala-sim gym-gazebo 1 doorway --body-port 18821`. It publishes the browser and body ports on host loopback. The LOGOS qualification runs the operator API on the simulator's private loopback and makes only the body port reachable from the cognitive client.

The optional body endpoint defaults to 127.0.0.1; set `body_bind` to the address accessible to the selected client. With the body endpoint enabled, the operator HTTP endpoint defaults to loopback. An operator explicitly selects a separate trusted address with `operator_bind` if needed. Keep the operator API isolated from cognitive clients when evaluating embodied behavior.

Skala launches independently. A compatible Talos client can connect to the body port using `bounded-v1` (see [Talos protocol PR](https://github.com/c-daly/talos/pull/72)). Both the simulator and a future commissioned hardware backend use this endpoint and describe their individual capabilities and limits. The existing physical drive and sensor code remains the basis for that backend.
