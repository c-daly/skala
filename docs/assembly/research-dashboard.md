# Research telemetry dashboard — deprecated v1

**Deprecated v1.** For the Pi 5 / OpenRB-150 / BNO085 / PCA9685 build use [Pi telemetry v2](telemetry-v2.md). The material below is retained for the hardware revision and test history it describes.

**IMU source change, 2026-12-08.** The saved layout’s `/opencr/imu/*` panels display telemetry from the former OpenCR. The selected Adafruit BNO085 needs a publisher and verified frame and units before the dashboard can show its readings.

Import `config/robot/foxglove-skala-robot.json` into Foxglove. The workstation
layout is named **Skala research telemetry** and uses the existing SSH connection at
`ws://127.0.0.1:18767`. The original layout remains available.

## Views

| Tab | Purpose |
| --- | --- |
| Robot sensors | Inspect camera and LiDAR coverage together. |
| Robot diagnostics | Inspect device diagnostics, Pi resources and ROS logs. |
| IMU | Plot calibrated acceleration and bias-corrected gyro counts; inspect OpenCR status. |
| Pi health | Plot CPU temperature and Wi-Fi signal; inspect load, memory and disk diagnostics. |
| Audio | Listen and inspect the waveform; compare stereo RMS/peak and clipping. |
| Capture quality | Compare audio delivery timing, audio format, camera calibration and LiDAR metadata. |
| Training readiness | Identify capture requirements and instrumentation still missing. |

The microphone publisher now also publishes `/audio/metrics` as
`std_msgs/msg/Float64MultiArray`, once per 200 ms of captured samples. Its layout
label contains the field names in order:

| Index | Measurement |
| --- | --- |
| 0, 1 | Left/right RMS in dBFS |
| 2, 3 | Left/right peak in dBFS |
| 4, 5 | Left/right fraction of samples at either PCM rail, from 0 to 1 |
| 6 | Frames in the window; normally 3200 at 16 kHz |
| 7 | Estimated delivery lag in milliseconds |

Silence floors at −96 dBFS. These are digital levels, not calibrated sound
pressure. Clipping below the digital rails cannot be detected by the rail
counter. Metrics plots use message receipt time; raw audio carries the
estimated first-sample timestamp. Metrics are summaries, not substitutes for
recording the original PCM.

The audio clock is anchored at the first read, then advanced by sample count.
Delivery lag is ROS time at publication minus the estimated end of the sample
window. Increasing lag can reveal buffering, sample-clock drift or clock
changes; it does not measure camera/audio synchronization or true ADC latency.

Use the Topics sidebar to check that data is arriving. Blank panels and frozen
traces must not be interpreted as healthy hardware or zero activity. Camera
calibration must be verified for the actual camera configuration; the presence
of `camera_info` alone does not establish a calibrated camera.

## Dataset boundary

- [ ] **Low priority — deferred:** continuous IMU telemetry while armed.
  Update the OpenCR firmware and Pi bridge together; initialize the sensor
  before operation and sample without delaying motor control or watchdogs.
  Reflash and verify sampling timing, units, axes and calibration before
  motion-training use. Retain the current disarmed-only bench behavior for now.

The Pi's `software/talos/robot_telemetry.py`, launched by
`scripts/skala-robot-telemetry`, publishes `/opencr/imu/accel_raw` and
`/opencr/imu/gyro_raw` as `geometry_msgs/msg/Vector3Stamped`. These are raw
counts, stamped by the Pi when the UART reply arrives. With calibration loaded
from `~/.config/skala/imu-calibration.json`, it also publishes
`/opencr/imu/accel_mps2` (bias and scale corrected, m/s²) and
`/opencr/imu/gyro_bias_corrected_counts` (bias corrected, still counts).
The saved IMU plots now use these corrected topics. No angular velocity in
rad/s or orientation estimate is implied. Polling targets 20 Hz while disarmed
and still pauses while armed. A bounded live check on 2026-12-03 measured
17.683 Hz over 145 samples, with 50–60 ms intervals; do not label this as a
verified 20 Hz stream.
It also publishes `/pi/cpu_temperature`, `/pi/wifi_signal_dbm` and
`/diagnostics` containing Pi health and OpenCR arm/stop/IMU status. A warning
for a latched stop is distinct from an IMU detection failure.

The bridge and launcher initially existed only on the Pi; both are now copied
into this workstation checkout. Earlier statements that no ROS IMU bridge
existed were incorrect. Do not run a second bridge against the same serial
port. The launcher distinguishes OpenCR from LiDAR using physical USB path
because their adapters have identical USB identifiers.

This dashboard does not record episodes. The existing simulation recorder
(`software/skala_sim/skala_sim/recorder.py`) records a fixed topic set to MCAP,
with manifests and a duration limit. It neither records the physical robot nor
includes `/audio/raw` or `/audio/metrics` in its present topic list.

Before accepting physical training episodes, implement and qualify:

- Timestamped requested and applied actions, control source/mode, head pose,
  measured motion, continuous calibrated IMU data during operation, and
  timestamped stop/fault transitions. Current diagnostics report sampled
  status; the existing raw bench IMU stream pauses while armed.
- Physical MCAP recording of original sensors, calibration, transforms,
  actions, observations and diagnostics, with an episode manifest describing
  task, outcome, hardware, firmware/software revisions and clock assumptions.
- Per-topic freshness/rate/dropout checks and replay-based validation of
  timestamp alignment and topic coverage. Avoid inferring track slip from
  encoders alone; independent motion estimates are needed.
- Explicit simulation/physical provenance and separate training/evaluation
  episodes. Simulator ground truth must remain identified as such.

The simulation layout already compares commanded forward speed, track
odometry and simulator truth, and compares IMU yaw rate with odometry. Those
plots are useful for model fitting and error inspection; they are not evidence
that the physical robot publishes equivalent data.

## Verification

On 2026-12-03, the imported layout persisted after reload and displayed live
stereo PCM, camera information and LiDAR scans. A live audio metrics window
contained 3200 frames and approximately 0.56 ms estimated delivery lag.
The initial camera information message reported zero width/height and zero
calibration matrices. This was superseded later on 2026-12-03: live camera
information now reports 800×600, `plumb_bob` distortion and populated intrinsic,
rectification and projection matrices. Calibration is being published; its
reprojection accuracy was not independently measured in this check.

Live ROS IMU samples were also verified, including accelerometer counts
`[372, -234, 16654]` and gyroscope counts `[-16, 13, 3]`. These are example
readings, not calibration offsets or performance measurements.

Run `python3 -m unittest software.talos.test_audio_metrics -v` for known-signal
checks of silence, sine-wave RMS, stereo levels, clipping and malformed frames.
On the Pi, source `config/robot/ros-env.bash` and inspect `/audio/metrics` while
the audio-enabled sensor session is running. Start/stop the sensor session
through its existing launcher or service; avoid a second microphone capture.
