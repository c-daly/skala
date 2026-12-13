# Skala SLAM simulation

Updated 2026-12-10. This simulation assembles the **current S1 fixed-track CAD, U1/U2 sensor hardware and SH1 cut-back shell pieces** in Gazebo Harmonic, using ROS 2 Jazzy in the workstation Docker container. It represents the assembled CAD target; the physical robot's assembly and qualification remain separate.

The first exercise is a visible LiDAR SLAM demonstration: drive Skala through a floorplan, watch its simulated A1 scan build a map in RViz, and inspect its camera feed. The room and robot assets are local; no downloaded Gazebo models or Pi connection are required.

## Click-to-target movement training

The Gazebo gym uses Skala’s tracked-vehicle physics in a six-metre-square arena. Each layout
has a separate simulator, so selecting a different layout can leave the previous world in
place. The following commands start individual worlds.

| Layout | Launch | Page |
| --- | --- | --- |
| Open floor | `scripts/skala-sim gym-gazebo 2 open` | [Open floor](http://localhost:18768) |
| Wall with doorway | `scripts/skala-sim gym-gazebo 1 doorway` | [Doorway](http://localhost:18771) |
| Offset partitions | `scripts/skala-sim gym-gazebo 1 offset` | [Offset walls](http://localhost:18772) |
| Generated obstacles | `scripts/skala-sim gym-gazebo 1 generated` | [Generated floor](http://localhost:18778) |

The [marker gym](http://localhost:18773/?goal=marker) keeps its browser port and checkpoint when switching among running worlds. The layout name appears in the URL query. Each worker simulates its own floor and pose.

The gym supports rates of 1, 2, 4 and 8 and reports the measured rate. Stop a foreground
launch with Ctrl+C, or append `--detach` to keep a world running after the terminal closes.
The launch command prints the corresponding Docker stop command.

Select **Start run** to drive toward the displayed X and Y coordinates. You can edit them
first, or click a spot on the map to start a run there. Each new attempt begins where Skala is.
The click supplies the target coordinate. The open-floor baseline uses simulator pose.
In the obstacle layouts the gym estimates pose by matching 36 lidar ranges to the known wall
map. Gazebo pairs each scan with track odometry at its acquisition time. On page load the gym
checks candidate poses across the room. During movement it checks the odometry prediction
and allows for the body staying put while the tracks slip. An ambiguous scan leaves the
position uncertain. The map fixes accepted hits at their acquisition positions. Amber shows
the latest registered scan and blue shows earlier hits from up to 32 retained scans. Successive
beams can sample different places along the same wall.

This exercise measures localization and movement towards a supplied goal. The learner chooses signed track speeds for half a simulated second.
Gazebo applies its drive and acceleration limits and reports the resulting motion.
Each completed move earns its signed reduction in distance to the target, minus
0.02 m for each active simulated second. For example, gaining 0.10 m in 0.50 s
earns +0.09 m of reward. An equally long pivot in place earns −0.01 m. The
learner looks one move ahead, so it can still choose a pivot that enables a
productive next move. The kinematic model uses 0.50 s per command. Gazebo
measures the time from the action request inside the simulator bridge through
stopping and settling. Playback rate and operator pauses are outside this clock.
Arrival is within 0.12 m of the target in the pose estimate, with a limit of 160 moves.
The inspector shows each move’s starting state, track commands, resulting state,
distance gained, time cost and net reward. Episode return sums those move rewards.
Saved experience keeps older motion and distance observations. Timed observations
supply mean net reward and estimates of action duration for choosing the next move.

For fast practice, run `scripts/skala-sim gym` and open [the kinematic gym](http://localhost:18769).
The speed selector goes up to 64×. **Practice 100 targets** trains on random starting poses
and goals. Switch **Learn from moves** off to try new goals with the memory frozen.
Batch practice displays sampled completed episodes during training and keeps the last one
for inspection. The kinematic obstacle layouts use simulated beam measurements and biased
odometry. Their collision checks use the robot footprint. On either backend the obstacle
state includes nearby returns in four sectors. The optional programmed detour guide builds
an occupancy grid from lidar returns and selects intermediate points around obstructions.
The learner still chooses the track commands and receives reward against the final target.
**Guide detours from lidar** defaults off. Select it before a trial to compare guided
movement with the learned policy on its own. Gazebo worlds and the
lightweight gym keep separate browser-local checkpoints.

The policy groups prior moves by goal bearing and distance. It estimates the effect of each
track command from observed displacement, rotation and benefit, and looks one move ahead so
a pivot can earn credit. Averages across all states supply estimates where local experience
is sparse. Run `node software/skala_sim/tests/waypoint_training.mjs` to repeat the frozen
open-floor evaluation against random commands, a turn-then-drive controller and aggregate
action effects alone.

Under **Session**, enable **Use recent action outcomes** below **Learn from moves**. The setting applies to the next trial or practice batch. Each trial keeps a state–action dictionary. For every command Skala actually executes in a state, the dictionary counts attempts and stalls. When Skala revisits a pose, it looks up matching states within 2 cm and 2° and uses the closest match. Waypoint states also match the target or intermediate waypoint and local obstructions. Visual marker states additionally distinguish sightings and camera observations. A command that stalled adds two to its ranking cost, and one that left the state adds one. A forward command can repeat as Skala reaches new positions. Move history shows when recall changes the preferred command. A new trial, including a retry of the same target, starts with an empty dictionary. Map-frame resets clear position-dependent entries. Temporary localization loss suspends their use until the robot has a reliable pose again.

The original 16-move window reduced repeated physical stalls from 11,034 to 324 in a frozen comparison with three training seeds and 48 held-out starts per layout. This measure counted a repeat within 12 moves across the two kinematic obstacle layouts. Doorway arrivals rose from 96 to 98 out of 144, and offset arrivals held at 87 out of 144. In a separate 30-command Gazebo test facing the doorway wall, repeated stalls fell from 26 to 14. Both runs timed out 1.30 m from the goal. On a clear route both Gazebo runs arrived in seven commands.

On those same 288 obstacle trials, the full-trial dictionary reduced repeated physical stalls from 2,403 with the 16-move window to 521 when repeats were counted over the whole trial. Both controllers reached 185 targets. In matched visual marker trials with one frozen RGB policy, arrivals went from 47 to 46 out of 72. The doorway regression in `software/skala_sim/tests/waypoint_recent_history.mjs` and `software/skala_sim/tests/marker_memory.mjs` checks recall after 36 intervening moves and a fresh start at the same pose.

The initial frozen evaluation (`software/skala_sim/validation/2026-12-08/waypoint-training.json`)
used 100 practice episodes followed by two held-out panels totalling 260 targets. The learned
policy and the hand-written controller each reached all 260. Random commands reached three.
Retaining only average track effects also reached all 260, so the open-floor task has yet to
show an advantage for state-specific recall.

## Locate a visible target

Choose **Goal → Visible marker · learned policy** in the [lightweight gym](http://localhost:18769/?goal=marker) or the [Gazebo marker gym](http://localhost:18773). **RGB** is the default. **Grayscale** is available for comparison and has its own browser checkpoint. Start with **Learn from moves** enabled and select **Train camera policy**. One batch runs six generations (1,152 simulated trials). Switch learning off to drive with the selected weights or use **Evaluate camera policy** for 100 frozen lightweight trials.

**Start run** places the panel at the displayed coordinates and starts the marker trial. Clicking the floor also starts a trial with the panel at that spot. The learned controller receives the current image and its previous track action. A fixed encoder samples a 45 × 24 grid and pools local color or brightness contrast across five horizontal regions. A learned filter combines those features. Learned action weights score eight track commands, including rotation.

With **Use recent action outcomes** enabled, the visual marker gym also keeps a trial-local map of where Skala saw the panel. The camera estimates bearing and range from the image and the panel's calibrated dimensions. RGB uses color and shape, and grayscale uses brightness contrast and shape. Track odometry and lidar scan matching place that estimate on Skala's map. In camera discovery, observations of floor edges supply the scan. The operator's placement supplies no coordinates to this process.

The map distinguishes **Marker never seen**, **Marker in view** and **Marker last seen**. After the panel leaves view, Skala can use its remembered bearing to turn back toward it. A fresh sighting updates the estimate. A partially visible panel can establish a sighting before a reliable range is available. Matching recent state-action pairs accounts for the sighting state, nearby observations, position and heading. The learned camera policy still scores moves while the marker is visible, and exploration still applies. The map estimate and the turn toward it are programmed aids. Each new marker trial starts with an empty landmark memory.

In an isolated Gazebo doorway run, a marker behind the wall produced no estimate. A second marker placed 1.30 m to the left came into view during a series of left turns. Skala mapped it, turned past it, then used the stored position to turn right and see it again in one command. This test used a frozen policy that otherwise kept turning left. In the kinematic evaluation with the original 16-move window, a frozen RGB policy reached 31 of 72 held-out targets with the setting off and 47 with it on, including 8 and 14 arrivals respectively on the 24 doorway placements. The full-trial dictionary reached 13 of those 24 doorway targets. These trials used one trained checkpoint. Run `node software/skala_sim/tests/marker_memory_batch.mjs` to evaluate the current controller on the same placements.

Under **Session**, enable **Learn from searched areas** to give the learned marker controller a record of where the camera has looked during this placement. The shaded floor cells estimate where a marker of the simulated panel's size could have been seen. Skala projects the calibrated camera view into 15 cm cells using its estimated pose and measured ranges. A nearby wall limits how far a view reaches. The inspector shows how many cells the latest frame added. A new placement, a retry or a change of map frame starts a fresh search map.

Before the first sighting, the gym predicts what fraction of the view after each of the eight track commands could be new. A single trainable weight sets the influence of that fraction on the choice of command. Insufficient range evidence gives a move a neutral contribution. The search weight starts at zero. The separate checkpoint inherits the matching camera controller when available. **Train camera policy** practices on mixed floors, including markers behind the starting heading and across partitions. Turn off **Learn from moves**, then click the floor to watch the saved policy. Move history identifies commands whose preference changed because of searched areas. **Use recent action outcomes** independently controls landmark recall and lookup of previous commands.

In a paired kinematic experiment, each controller trained for 576 trials per seed. Three training seeds each tested the same 72 placements on four unfamiliar layouts. Adding coverage changed confirmed sightings from 154 to 155 across the 216 runs per condition. Mean time to sighting went from 17.15 to 17.40 simulated seconds with a 50-second cap on misses. Turns that revealed no new floor rose from 47.1 to 53.8 per 100 search moves, and arrivals fell from 89 to 67. With the marker initially outside the camera angle on a clear sightline, the coverage-trained controllers found it in 7.64 seconds on average versus 9.50. With a wall initially blocking the sightline, the means were 44.57 and 41.96 seconds respectively. Zeroing the learned search weight after training changed zero individual arrival outcomes. The joint training changed other movement weights, so the arrival difference cannot be attributed to the search weight alone.

In a separate Gazebo doorway trial, replaying each camera frame added zero searched cells. Seven left turns revealed more floor, while the region immediately behind the partition stayed unsearched. Reproduce the paired kinematic comparison with `node software/skala_sim/tests/search_coverage_training.mjs --experiment --train-seed=61217` and repeat with seeds 61218 and 61219. The measurements and individual outcomes are in `software/skala_sim/validation/2026-12-10/search-coverage-comparison.json`.

Training uses the cross-entropy method. Each generation evaluates 32 candidate weight vectors on the same six generated scenes. Each arrival within 12 cm earns one point. Each active simulated second costs 0.02 points. A kinematic timeout after 160 half-second moves scores −1.60. The six candidates with the highest summed returns update the sampling mean and spread. The highest scorer competes again in the next generation. Equal scores across the whole population leave the distribution intact. Training varies placement, initial heading and background colors across scenes. The three policy initialization seeds share the same training and held-out scenes in both camera modes. User-placed training trials have their own cohort and depend on the operator's placements. Changing the cohort discards incomplete rankings and preserves completed generations.

Every autonomous track command independently has a chance ε of being sampled uniformly from all eight commands. The draw can select the same command as the policy. The inspector shows the active schedule, ε, and the number of exploratory moves. Move history records ε and the source of each command.

Under **Session**, **Moves per trial** defaults to 160 and **Starting ε (%)** defaults to 20. New settings take effect on the next placement, automatic retry or practice batch. With **Decay ε per trial** enabled, each trial restarts the curve, including automatic retries and individual trials within a batch. A one-move trial uses the starting value. Starting values at or below 10% hold that value. At 0%, the policy supplies every command.

To continue learning after camera training, leave **Learn from moves** on, enter **Starting ε (%)**, and place a marker. **Start manual runs at set ε** is on by default. The first command uses the entered percentage, and the completed trial contributes its score to camera training. Placing another target manually restarts the epsilon schedule. Automatic retries and marker respawns follow the selected decay mode.

**ε decay rate (×)** scales both schedules. At 1×, accumulated ε halves every 10,000 commands, and per-trial ε reaches the floor on the final allowed move. At 2×, both curves cover the same decay in half as many moves. At 0×, ε holds steady. Rate edits take effect on the next trial or practice batch. With accumulated decay, changing only the rate keeps the current ε and changes how fast future moves reduce it.

With accumulated decay and the manual-start switch off, completed commands in this browser tab carry across maps, retries, sensor switches and reloads, including moves with learning switched off. Changing the starting percentage starts a new curve on the next trial. Clearing movement memory also resets the curve. The Session readout shows the next starting percentage. When manual and automatic starts use different rules it shows both values. The inspector identifies the last executed command separately.

The reproducible camera comparison uses matched exploration draws and matched experience counts across each batch generation. The interactive gym uses the selected decay schedule. Two of the six batch training scenes begin near an outer wall facing outward. Arrival and active simulation time determine the reward.

**Learn from moves** updates the saved controller. Waypoint learning records the outcome of each command. In learned-marker mode each completed training trial scores a candidate and selection occurs after a full generation. Switching learning off runs the saved weights with exploration and keeps trial results available.

**Moves per trial** accepts `10000`, `10,000` or `10k` for a 10,000-move limit. **Trial moves** shows the current trial’s count and accepted limit. Reaching the goal ends the trial early. **Move history** keeps every completed command in the displayed trial and shows up to 200 rows per page. **Older moves**, **Newer moves** and **Latest** navigate the history.

**Robot camera observation** shows the frame after each completed action in a marker trial, including the final move. The caption shows the estimated translation and change of heading since the previous observation. Selecting camera discovery opens the preview above the floor and displays a current frame, including while stopped or using a waypoint. Gazebo supplies its onboard image. The lightweight gym renders the walls for discovery. On the known floor its two-tone backdrop can look identical between frames when the marker is out of view.

**Layout knowledge** selects a known floor, lidar discovery or camera discovery. In discovery, wheel odometry predicts the next pose and the selected sensor aligns observations to previously measured surfaces. The mapper accepts no layout geometry. In lidar mode, amber dots are the current scan and blue cells are registered hits. Only the endpoint of a beam marks an obstacle. A later beam passing through a cell can clear it, keeping unsampled doorways open on the display. In camera mode, purple marks are forward-facing floor-edge estimates from the RGB image, using camera calibration and a level floor. If an observation has insufficient overlap to register, the preview still updates and the map reports the omitted observation.

The operator sees the placed marker as a magenta square and ring in either discovery mode. The learned marker policy receives image features, its previous action and, in lidar discovery, measured sector clearances with separately trained weights. The placement coordinates are reserved for the world, arrival scoring and the operator display. Switching sensors clears the sensor map, keeps the target and continues the current trial from its current move count. A learned-marker trial spanning two policies is excluded from candidate scoring.

The magenta ring shows the 12 cm arrival radius. The center dot and green path show the simulator’s physical robot position during a marker trial. The scorer remembers entry into the ring during a move, including a crossing followed by an exit before the tracks stop. Placing a marker within range counts immediately with zero moves. Resetting the robot skips the displacement caused by teleportation.

The first suggested marker and **Move marker after arrival** sample clear floor across the layout, at least 0.8 m from Skala. Both sides of the doorway wall are eligible, including places hidden by the wall. The camera can see an occluded marker once Skala moves into view. To try this from the doorway starting pose, place the marker at **X = 1.6, Y = 0**. Moving the marker after arrival starts the next trial from the arrival pose. An automatic timeout retry keeps the same coordinates.

**Results → Completed trials** retains up to 100 interactive trials or batch results in the current tab across reloads. Every completed track command counts, including a pivot. **Clear movement memory** resets the selected policy and leaves completed trial results available.

**Next placed trial** selects the floor for each placement or automatic retry. **Random saved layout** draws from the open floor, doorway and offset partitions with clearance for the target. **Generate new layout** samples four separated, axis-aligned obstacles, with a new seed recorded in the completed trial. Both the simulator and browser map use those wall positions. **Reset robot on timeout** places Skala at the start pose. **Auto-continue on timeout** retries the same target and applies the selected floor option. Enabling it after a timeout also starts the next trial, including after a reset. Either switch can be used on its own. An unsuccessful programmed marker sweep also ends a trial. Batch training has its own generated placements.

**Marker · programmed search baseline** turns left until a magenta panel of known proportions appears, uses its 22 cm height and the camera calibration to estimate a destination, then uses the waypoint movement learner. The recent outcomes setting applies to that driving phase. Before sighting, marker range and bearing are unknown. With learning enabled, search pivots enter saved movement experience with the elapsed time, rotation and unknown distance progress.

Start the lightweight server with `scripts/skala-sim gym` or the Gazebo world with `scripts/skala-sim gym-gazebo 1 visible --detach`. Run `node software/skala_sim/tests/learned_camera.mjs` to repeat the matched RGB/grayscale trials, untrained and blank-camera controls, frozen replays and obstacle layouts. The browser workflow checks are `software/skala_sim/tests/camera_policy_browser.cjs` and `software/skala_sim/tests/marker_gym_browser.cjs`. The latter exercises the programmed baseline.

### Single-marker evaluation

The initial experiment below predates per-command exploration. Each camera input used the same three policy initialization seeds, six training generations per seed, and 100 held-out placements per layout. Training used the open floor. Each row sums the outcomes over the three seeds.

| Lightweight trials | RGB arrivals | Grayscale arrivals |
| --- | ---: | ---: |
| Open floor, untrained | 0/300 | 2/300 |
| Open floor, trained | 293/300 | 292/300 |
| Open floor, trained with camera blanked during evaluation | 0/300 | 0/300 |
| Doorway, trained | 203/300 | 220/300 |
| Offset partitions, trained | 161/300 | 190/300 |

In Gazebo, each camera mode ran one frozen trial from the origin with the marker at (0.60 m, 0.90 m). Both policies timed out after 160 moves. RGB used 133.31 active seconds and grayscale used 140.15. The per-seed lightweight results and the Gazebo trials are recorded in `software/skala_sim/validation/2026-12-09/learned-camera-results.json`.

These trials measure arrival at a single panel. Decoys are planned for a separate target-selection experiment. That experiment should record correct arrivals, decoy contacts and timeouts.

The initial single-pulse exploration experiment used a 5% ε floor during both training and evaluation. The same lightweight panels produced 299/300 RGB arrivals on open floor, 222/300 at the doorway and 188/300 among offset partitions. Grayscale reached 299/300, 229/300 and 200/300 respectively. The per-seed results are in `software/skala_sim/validation/2026-12-09/move-exploration-results.json`.

The wall-start experiment compared ε floors of 5%, 10% and 15% in training. On 100 held-out wall starts repeated across three RGB policy seeds with random moves disabled, the trained controllers reached 241/300, 275/300 and 191/300 targets respectively. The 10% floor also had the highest total on the center-start panel. In a Gazebo trial starting near the wall at (2.77, −2.58) and aiming for (1.5, −2.3), the default seed 91317 timed out after 160 moves. The highest wall-scoring checkpoint (seed 20903, 98/100 on the wall panel) arrived in 100 moves with random moves disabled. Both used the same controller architecture and training budget. The [wall-trained RGB example](http://localhost:18773/?goal=marker&policy=wall) loads that checkpoint with learning off and the normal runtime ε. It uses a separate browser checkpoint. The experiment record is `software/skala_sim/validation/2026-12-09/wall-learning-and-layouts.json`.

## Open the demonstration

From the repository root in WSL, with Docker Desktop running:

```sh
scripts/skala-sim start floorplan
```

This builds the image if necessary, starts the container, builds the simulation and RViz control packages in its persistent home, then opens **Gazebo and RViz**. Gazebo follows the detailed CAD robot. RViz opens maximized with the live SLAM map, a lightweight robot outline, red LiDAR returns, camera image and **Skala Drive** panel. The first image build downloads substantial ROS/Gazebo dependencies; subsequent starts reuse it. WSLg's X11 socket must exist at `/mnt/wslg/.X11-unix/X0`.

The command returns after starting the windows. In **RViz → Skala Drive**, click **Enable WASD**. Keep RViz focused, hold **W/S** to move forward/reverse and **A/D** to turn. Releasing keys stops motion. **Space** or **STOP** disables controls until Enable WASD is selected again. Losing RViz focus also stops keyboard control. These keys publish ROS commands directly from RViz; the browser is optional.

The 12 × 10 m floorplan has five furnished rooms, a 1.48 m clear central corridor, 1 m doorways and connecting passages that form loops. Skala starts in the middle of the corridor facing east. Turn left into the studio, or drive along the corridor to the other doorways. The map starts unknown; explore to reveal it. Scroll over the RViz map to zoom. This layout reference is **not supplied to SLAM**:

![Five-room teleoperation floorplan](../../software/skala_sim/web/floorplan.svg)

For an Xbox-compatible **XInput controller connected to Windows**, run this in another WSL terminal, leaving RViz visible:

```sh
scripts/skala-sim controller
```

Hold **LB** and use the **left stick**. Release LB to stop motion; **B** disables controls. After a stop, release and press LB again to resume. Ctrl+C exits the bridge and stops. The bridge reads Windows XInput and sends local simulation commands; RViz remains the display, and browser focus is not required. PlayStation/other devices that do not expose XInput can use the browser mapping option below. No physical controller was available for qualification; only the XInput load/probe and synthetic browser gamepad path were checked.

To use the smaller lab and its automatic mapping route, first stop the current simulation, then run:

```sh
scripts/skala-sim stop
scripts/skala-sim start lab
scripts/skala-sim demo
```

The route follows six waypoints on the clear central floor using the **SLAM-estimated pose**. It does not read simulator ground truth. It stops at the end, on Ctrl+C, or if an obstacle is too close in the forward scan. This is a demonstration controller for this world, not a general navigation planner. Do not run it alongside teleoperation or the functional check.

## Foxglove telemetry dashboard

The simulation launch starts **Foxglove Bridge and the recording service automatically**, alongside Gazebo, SLAM and the command guard. They do not need individual toggles. Driving stays disabled until an input mode is enabled, and recording starts only on request.

Install [Foxglove Desktop](https://foxglove.dev/download), sign in, and open the local connection:

```sh
scripts/skala-sim dashboard
```

The endpoint is **`ws://localhost:18766`**. Docker publishes it on host loopback only. This local connection needs no cloud device registration or device token. Account activation codes and account identifiers are not part of the repository configuration.

Import [the Skala layout](../../software/skala_sim/config/foxglove-skala.json) through **Layouts → Import from file**. Its three tabs provide:

| Tab | Contents |
| --- | --- |
| Drive and map | Large SLAM map, LiDAR, robot pose, camera and commanded/odometry/ground-truth speed plot |
| Sensor diagnostics | IMU yaw and acceleration, head joints, bridge/container resources and ROS logs |
| Record and review | Start/stop recording service buttons, recording status, control mode and session instructions |

The resource panel reports the bridge process and its container environment; it is not a physical battery or motor monitor. Unimplemented hardware measurements are not synthesized. Drive with RViz WASD or the Windows controller bridge while Foxglove displays telemetry. RViz keyboard control stops when focus leaves RViz. The controller bridge does not depend on window focus.

Foxglove's [example gallery](https://docs.foxglove.dev/docs/getting-started/explore-examples) supplies other prebuilt layouts with example datasets: **Ctrl+K → Getting started → Explore examples**. Adapt their topics before using them with Skala. [Layouts](https://docs.foxglove.dev/docs/visualization/layouts) can be duplicated, exported and imported; save distinct layouts or use tabs for different experiments. Importing a layout does not start or stop ROS services.

### Record and replay an experiment

In **Record and review**, select **Start MCAP recording**, drive, then **Stop and save MCAP**. Equivalent terminal commands are:

```sh
scripts/skala-sim record start
scripts/skala-sim record stop
```

Each recording has a timestamped directory under `/home/ros/bags/skala/` in the persistent Docker home, containing a source/scenario manifest, recorder log and `bag/` MCAP data. It captures camera, scan, IMU, odometry, simulator truth, transforms, map, joints and command/mode streams using simulation time. The manifest records wall time separately. Recordings stop after five wall-clock minutes or when free space drops below 1 GiB; starting requires 2 GiB free. Repeated recording sessions still consume disk space and need retention management.

Copy a completed episode to the workstation, replacing `EPISODE` with the directory reported by recording status:

```sh
docker cp skala-ros2-ros-1:/home/ros/bags/skala/EPISODE ./skala-recording
```

Open the `.mcap` file in Foxglove to review it with the same layout. Recording service buttons require the live connection; they do not operate during file playback. Raw recordings are local and are not automatically uploaded or committed. MCAP preserves the observed messages; a saved SLAM pose graph is a separate artifact when mapping must resume.

## Optional browser controls

Open [the local control panel](http://localhost:18765) and select **Enable manual controls**. This takes control from RViz keyboard mode or the automatic route. The browser provides a compact camera/map preview and flexible Gamepad API mappings; RViz is the primary full-size map display. Use these controls:

| Input | Driving | Stop |
| --- | --- | --- |
| Keyboard | Hold **W/S** for forward/reverse and **A/D** to turn left/right. The browser page must have focus | Release the keys to stop motion; **Space** disables controls |
| Standard gamepad | Connect a USB or Bluetooth controller to Windows, choose **Controller**, press a controller button to expose it to the browser, then enable controls. Hold **LB/L1** and use the **left stick** | Release LB/L1 to stop motion; **B/Circle** disables controls |

The panel uses the browser's [Gamepad API](https://developer.mozilla.org/en-US/docs/Web/API/Gamepad_API/Using_the_Gamepad_API/), so the controller stays attached to Windows. No USB device forwarding into WSL or Docker is needed. Xbox/PlayStation-style standard mappings use axes 1/0 and buttons 4/1; the panel exposes axis/button indices, inversion settings and live raw values for other mappings. A particular physical controller still needs a connection test. Browser tests used synthetic gamepad input; that does not establish compatibility with every controller.

The **Stop** button latches a stopped mode. Enable manual controls again to resume. Changing input, losing browser focus, hiding/closing the page or disconnecting the controller stops browser commands. A relay enforces speed limits and a 0.5-second command timeout. RViz keyboard, controller/browser, automatic and stopped modes are explicit; inactive sources are ignored. Deceleration still follows the simulated drive limits.

Stop the background simulation and its windows with:

```sh
scripts/skala-sim stop
```

The development container and stored files remain. `scripts/skala-sim gui` is the foreground alternative; use Ctrl+C in that terminal. Background launch logs are retained at `/home/ros/skala-sim.log` inside the container. The HTTP control port is bound only to `127.0.0.1:18765` on the host; it does not expose DDS to the Pi.

`scripts/skala-sim headless floorplan` runs the same physics, sensor rendering and SLAM without desktop windows. `lab` is the default when no world is specified. Do not launch a second copy while one is running: both use the same ROS topics and Gazebo partition. Simulation discovery stays local to the container. The Pi is unchanged.

## What is running

```mermaid
flowchart LR
    CAD[Current CAD geometry] --> GZ[Gazebo: tracks and moving camera head]
    DRIVE[Teleop or bounded demo] --> GUARD[Command timeout and limits]
    GUARD --> GZ
    GZ --> SCAN[Simulated LiDAR scan]
    GZ --> ODOM[Track odometry]
    SCAN --> SLAM[SLAM Toolbox]
    ODOM --> SLAM
    SLAM --> MAP[Map and estimated pose in RViz]
    GZ --> SENSORS[Camera and OpenCR IMU topics]
    MAP --> FOX[Foxglove dashboard]
    SENSORS --> FOX
    ODOM --> FOX
    SENSORS --> BAG[MCAP experiment recording]
    MAP --> BAG
    GZ -. independent check .-> TRUTH[Ground-truth motion]
```

| Interface | Purpose |
| --- | --- |
| `/sim/cmd_vel` — `geometry_msgs/msg/Twist` | Automatic/check forward speed and yaw rate; accepted only in demo mode |
| `/sim/teleop/cmd_vel` | Manual commands from the browser; accepted only in manual mode |
| `/sim/keyboard/cmd_vel` | Native RViz commands; accepted only in keyboard mode |
| `/sim/control_mode`, `/sim/control_mode/state` — `std_msgs/msg/String` | Select/report `keyboard`, `manual` (Windows controller/browser), `demo` or `stopped` |
| `/sim/head/pan`, `/sim/head/tilt` — `std_msgs/msg/Float64` | Head angles in radians; positive pan turns left, positive tilt looks down |
| `/sim/scan` | 360 idealized LiDAR returns at 5 Hz, 0.15–12 m range |
| `/sim/camera/image_raw`, `/sim/camera/camera_info` | 640 × 368 RGB image and ideal camera calibration at 5 Hz |
| `/sim/imu` | Idealized IMU at the approximate OpenCR location, 50 Hz |
| `/sim/joint_states` | Simulated pan/tilt positions |
| `/sim/odom` | Track-controller dead reckoning; this is not independently measured motion |
| `/sim/ground_truth/odom` | Simulator motion for validation only; not an input to SLAM or the demo controller |
| `/map`, `/tf`, `/tf_static` | SLAM occupancy grid and `map → odom → base_footprint → base_link → sensors` transforms |
| `/clock` | Simulation time; SLAM, state publication and RViz use it |
| `/sim/record/start`, `/sim/record/stop` — `std_srvs/srv/Trigger` | Start/stop a bounded local MCAP recording |
| `/sim/record/state` — `std_msgs/msg/String` | Idle, active episode or saved/failed recording status |

The camera head uses the CAD limits: pan ±90°, tilt −45° to +30°. The OpenCR IMU is published for inspection and future fusion; **this initial SLAM configuration uses LiDAR and track odometry, without IMU fusion**. Camera-based SLAM and stereo audio simulation are not implemented.

The source package is `software/skala_sim/`. Gazebo Harmonic is the supported pairing supplied by Jazzy's `ros_gz` packages ([Gazebo installation guidance](https://gazebosim.org/docs/harmonic/ros_installation/)). SLAM uses [SLAM Toolbox's Jazzy implementation](https://github.com/SteveMacenski/slam_toolbox/tree/jazzy), not a preloaded map of the test room.

## Geometry, physics and limits

The visual meshes are derived from the existing CAD in metres. Their source hashes and frame positions are recorded in `software/skala_sim/models/skala/geometry.json`. Manufacturing STEP/STL files are not rewritten. Visual-only vertex clustering uses a 0.25 mm grid to reduce small CAD details; the maximum vertex displacement is about 0.217 mm. The A1 shape remains an illustrative model based on the retained datasheet, and the camera optical origin is an approximation.

Gazebo's [TrackController](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1TrackController.html) and [TrackedVehicle](https://gazebosim.org/api/sim/8/classgz_1_1sim_1_1systems_1_1TrackedVehicle.html) drive rigid track contact envelopes. The individual printed link visuals do not circulate. Collision shapes simplify the chassis, payload, camera and shell. This supports contact-based driving and mapping experiments; it does not reproduce link articulation, tooth engagement, track tension, motor current, stall torque or printed-part flex.

Mass, center of mass, inertia, friction, steering efficiency and acceleration limits are **unmeasured estimates** in `software/skala_sim/config/parameters.json`. The initial total mass is 2.34 kg. The camera, scan and IMU have idealized timing and measurements; reflectance failures, rolling scans, camera exposure/autofocus and measurement noise are not modeled. A successful map or obstacle crossing is not a qualification of real Skala traction or climbing performance.

The desktop viewers use the workstation's **RTX 5070 through Mesa D3D12/WSLg**. The GUI Compose override exposes `/dev/dxg` and mounts `/usr/lib/wsl` read-only, following [Microsoft's container guidance](https://github.com/microsoft/wslg/blob/main/samples/container/Containers.md). The earlier forced software viewer configuration was removed after sluggishness was observed. RViz uses inexpensive display geometry; Gazebo retains the full CAD meshes. The separate headless sensor server still uses bounded Mesa software rendering with [Gazebo's EGL path](https://gazebosim.org/api/sim/8/headless_rendering.html). Real-time speed depends on workstation load; camera and LiDAR rates refer to simulation time.

## Refine the estimates with real telemetry

The available sensor set supports later calibration: drive-sprocket feedback, the OpenCR IMU, camera and LiDAR. Record timestamped velocity commands, encoder positions/velocities, IMU, scans, images, camera calibration and the frame transforms together in a ROS bag. Keep the actual hardware topic names and frame conventions in that run's manifest; `/sim/...` names above belong to this simulator.

1. Measure mass, center of mass and sensor mounting transforms directly. First calibrate distance per sprocket revolution on a low-slip straight run. The CAD nominal pitch is 12 mm with 16 sprocket teeth, giving 0.192 m of track advance per revolution; verify the actual geometry and encoder conversion.
2. Run repeated straight starts/stops and left/right turns at several modest speeds on a recorded floor surface. Use camera/LiDAR localization or a measured course as the independent motion reference. Include stationary IMU samples to estimate bias and noise.
3. Compare wheel-implied distance with independent actual travel. For forward travel with nonzero expected distance, `slip_fraction = (expected_distance - actual_distance) / expected_distance`. For turns, compare full position and heading trajectories; tracked steering includes lateral sliding as well as longitudinal slip. The IMU gyro helps measure rotation, while acceleration integration alone drifts.
4. Fit a small set of parameters against these runs, then check different, withheld runs. Record uncertainty and surface dependence. A friction value, wheel scale error and steering-efficiency adjustment can compensate for one another; a single trajectory does not uniquely identify all of them.
5. Commit the revised parameters with the telemetry/run IDs, measurement method, before/after errors and remaining limitations. Keep the initial estimates in version history. Add actuator or sensor models when the observed effect cannot be expressed by the existing parameters.

Edit the parameter file and regenerate SDF/URDF using the standard-library Python generator:

```sh
python3 software/skala_sim/skala_sim/description.py
```

Run `scripts/skala-sim stop`, then `scripts/skala-sim start floorplan` to rebuild the packages and load the changes. For changed CAD, regenerate the visual assets first:

```sh
.venv/bin/python cad/export_simulation.py
python3 software/skala_sim/skala_sim/description.py
```

Mass/inertia calibration does not make this velocity-controlled track model an electrical motor model. Effort, current, stall and thermal behavior require an additional drivetrain implementation.

## Functional check

On a freshly started world, with no teleop or demo process sending commands:

```sh
scripts/skala-sim check
```

The check requires real ROS messages, verifies room-scale scan returns, camera content/calibration, IMU gravity and frames, drives and turns the physical simulated model, checks command expiry, moves the camera joints, and requires a SLAM map and complete camera transform chain. It retains JSON, camera images and a map image under `/home/ros/sim-validation` in the persistent Docker home. Failures exit nonzero and are retained in the receipt.

## Recorded demonstration — 2026-11-27

The [functional check](../../software/skala_sim/validation/2026-11-27/validation.json) passed: 360 finite LiDAR returns, a populated 640 × 368 camera image, IMU gravity, 0.346 m forward travel, 0.903 rad turning, pan/tilt motion, and a 237 × 237 SLAM grid at 2.5 cm resolution. Command expiry stopped the robot; manual priority and the stop latch each prevented automatic commands from moving it.

The [mapping route](../../software/skala_sim/validation/2026-11-27/demo.json) reached all six waypoints in 49.5 seconds using SLAM transforms, without reading ground truth. The [browser checks](../../software/skala_sim/validation/2026-11-27/controls-validation.json) demonstrated keyboard-driven motion and tested release, Space, focus loss, synthetic gamepad steering/hold/stop/disconnect, and rejected stale commands. **A physical controller and the physical robot were not tested.**

![Live Skala control panel, camera and completed SLAM map](../../software/skala_sim/validation/2026-11-27/controls.png)

![CAD-based Skala rendered in the Gazebo room](../../software/skala_sim/validation/2026-11-27/gazebo-window.png)

The [RViz capture](../../software/skala_sim/validation/2026-11-27/rviz-window.png) shows the live map, scan, camera and CAD model. The [qualification record](../../software/skala_sim/validation/2026-11-27/qualification.json) pins the exercised sources and artifacts and records limits and resolved failures. An initial one-shot control-mode request preceded DDS discovery; the check now waits for the command subscriber before sending it. Earlier route callbacks lagged when handled once per control tick; a dedicated executor now services scan and transform updates.

The workstation's [Docker guide](../assembly/ros2-workstation-docker.md) covers the underlying container, persistent volumes and separation from later Pi networking. Physical qualification continues under the [commissioning procedures](../assembly/commissioning-v2.md).

The larger floorplan passed its [sensor, motion and SLAM checks](../../software/skala_sim/validation/2026-11-27/floorplan/validation.json). [Native RViz keyboard movement was confirmed interactively](../../software/skala_sim/validation/2026-11-27/floorplan/rviz-interactive.json); automated Windows/X11 input injection had intermittent focus/coordinate failures, retained with the evidence. The [Foxglove transport check](../../software/skala_sim/validation/2026-11-27/floorplan/foxglove-transport.json) received live messages across the map, scan, camera, IMU, odometry and transforms and discovered both recording services.

The [desktop dashboard check](../../software/skala_sim/validation/2026-11-27/floorplan/foxglove-dashboard.json) exercised both recording buttons. [MCAP readback](../../software/skala_sim/validation/2026-11-27/floorplan/recording.json) recovered 49,377 messages over 40.0 simulation seconds, including deserialized images, scans, IMU, odometry, map and transforms. This was a stationary capture and does not establish moving-recording performance under every workload. The bridge requires the newer Foxglove SDK WebSocket protocol; an initial probe using only the legacy protocol failed its handshake, while SDK protocol negotiation passed.

![Foxglove live Skala map, camera and speed telemetry](../../software/skala_sim/validation/2026-11-27/floorplan/foxglove-dashboard.png)

The [robot connection guide](../assembly/telemetry-v2.md) supplies the Pi bridge and Windows SSH tunnel for initial telemetry viewing. The physical robot will need its own verified topic/frame mapping and control protections before reusing control panels. Physical drivers, Nav2 autonomous navigation, IMU/encoder fusion, hardware diagnostics and calibration remain separate work. Selecting the simulator dashboard does not configure those capabilities.
