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
ros2 launch skala_sim gym.launch.py scenario:=doorway rate:=1 body_port:=18821 body_id:=Skala
```

For local development, the existing launcher also accepts `scripts/skala-sim gym-gazebo 1 doorway --body-port 18821 --body-id Skala`. It publishes the browser and body ports on host loopback. The LOGOS qualification runs the operator API on the simulator's private loopback and makes only the body port reachable from the cognitive client.

The optional body endpoint defaults to 127.0.0.1; set `body_bind` to the address accessible to the selected client. With the body endpoint enabled, the operator HTTP endpoint defaults to loopback. An operator explicitly selects a separate trusted address with `operator_bind` if needed. Keep the operator API isolated from cognitive clients when evaluating embodied behavior.

Skala launches independently. A compatible Talos client can connect to the body port using `bounded-v1` (see [Talos protocol PR](https://github.com/c-daly/talos/pull/72)). Both the simulator and a future commissioned hardware backend use this endpoint and describe their individual capabilities and limits. The existing physical drive and sensor code remains the basis for that backend.

### Body identity across connections

Configure the same `body_id` on every launch of one body. Choose a distinct name for each independent body, including separately remembered simulations. Names are case-sensitive printable strings with no surrounding whitespace. Changing a name identifies a different body. Plan any memory migration separately.

The manifest and results carry the configured name for provenance. Every lease still receives a fresh `entity_id`, which requests must echo. A previous lease cannot issue commands through a new one. Omitting the name preserves the legacy session-only interface. Such a session supplies no persistent identity for memory.

A changed body name before dispatch ends the lease with `unavailable`. If the name changes during the request or the returned reading carries a conflicting name, the server withholds the result and ends the lease with `uncertain`. Do not replay the request.

## Drive the simulated tracks and camera

Start the visible-marker world with the optional direct body interface.

```bash
scripts/skala-sim gym-gazebo 1 visible --detach --body-port 18821 --body-mode direct
```

Open [Direct controls](http://localhost:18773/controls.html) or follow **Direct controls** from the Gazebo waypoint gym. The panel also works without a body port. **Take control** grants one operator exclusive access. Other tabs can watch the camera, track targets, odometry and measured pan and tilt, including during a Talos session.

1. Set left to `0.04` and right to `0.09` m/s. Select **Drive** to curve left.
2. Change right to `0.04` and select **Update** to straighten while rolling. Camera angles apply live in degrees. Pan left is positive and tilt down is positive.
3. Choose **Zero both** to brake and keep control. **Stop**, Escape, leaving the page or losing focus requests a stop and releases control. The guard also ends an idle session after 30 seconds.

Stop this simulation with `docker stop skala-waypoint-visible`.

### Body interface

The default body mode still exposes `track_pulse` alone. Select `body_mode:=direct` in the ROS launch or `--body-mode direct` in the launcher for the four setpoints below. Each command contains one or more named, single-element arrays. The provider validates the entire proposed state before applying any change. Read the manifest for the active limits.

| Actuator | Unit | Current simulated range |
|---|---|---|
| `left_track`, `right_track` | m/s | −0.3644 to +0.3644 each, subject to the pair limits |
| `camera_pan` | radians | −π/2 to +π/2 |
| `camera_tilt` | radians | −π/4 to +π/6 |

Given left and right velocities L and R, commanded forward speed is `(L + R) / 2` and yaw rate is `(R - L) / 0.286`. The absolute limits are 0.25 m/s and 0.8 rad/s. Equal speeds go straight, opposite speeds of equal magnitude turn in place. Acceleration limits and ground contact affect actual motion.

For example, send `{"left_track":[0.04],"right_track":[0.09]}`, then `{"right_track":[0.04]}`. Each track update starts a **four-second wall-clock lease** for the resulting pair. Omitted values carry forward. Reads and camera changes such as `{"camera_pan":[0.24]}` leave the drive deadline unchanged. Sending zero to both tracks cancels the drive timer. The camera holds its requested position.

Expiry, loss of required feedback, clock rewind or a detected body disconnect ends the lease. A separate command guard drops velocity if it receives no refresh within 0.5 seconds. After interruption, open a new session to issue a new command. World changes and ordinary pulses require a separate gym session. Starting a pulse session centers the camera and waits for both joints, because waypoint vision expects a level, forward view.

Alongside `range_scan`, observations report requested `track_target` and `camera_target` pairs and measured `body_velocity` (forward m/s, yaw rad/s) and `camera_position` (pan, tilt in radians). A command returns a fresh observation before dispatch and another after acknowledgment. A moving interval can have `settled=false`. A zero target may still have a measurable braking interval. These checks cover simulation only.

To exercise the panel on a **disposable**, idle gym with Playwright and Chrome installed, run `node software/skala_sim/tests/direct_controls_browser.cjs 18773`. The check moves the simulated robot. Set `PLAYWRIGHT_MODULE` and `CHROME_BIN` to override local discovery.
