#!/usr/bin/env bash
set -euo pipefail

duration=${DURATION_SECONDS:-600}
audio_device=${AUDIO_DEVICE:-hw:CARD=wm8960soundcard,DEV=0}
output=$(mktemp -d "${1:-/tmp}/skala-g1.4.XXXXXXXX")
printf 'Logs and recordings: %s\n' "$output"

# ROS setup scripts may reference unset variables.
set +u
source /opt/ros/jazzy/setup.bash
set -u

pids=()
# Allow up to 35 seconds for ROS camera discovery before recording starts.
monitor_timeout=$((duration + 75))
cleanup() {
    for pid in "${pids[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
    wait || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

timeout "$monitor_timeout" env PYTHONUNBUFFERED=1 ros2 topic hz /scan \
    >"$output/lidar-hz.log" 2>&1 &
lidar_pid=$!
pids+=("$lidar_pid")

kernel_start=$(date '+%Y-%m-%d %H:%M:%S')
if dmesg >/dev/null 2>&1; then
    timeout "$monitor_timeout" dmesg --follow-new >"$output/kernel.log" 2>&1 &
    pids+=("$!")
elif journalctl -k -n 1 --no-pager --quiet 2>/dev/null | grep -q .; then
    timeout "$monitor_timeout" journalctl -k --since "$kernel_start" --follow --no-pager \
        >"$output/kernel.log" 2>&1 &
    pids+=("$!")
else
    printf 'Kernel logs unavailable to this user.\n' | tee "$output/kernel.log"
fi

camera_pid=''
camera_topic=${CAMERA_TOPIC:-}
camera_launcher="$HOME/.local/bin/skala-camera"
if [[ -z $camera_topic && -x $camera_launcher ]]; then
    printf 'Starting Camera Module 3 with skala-camera.\n'
    "$camera_launcher" >"$output/camera-node.log" 2>&1 &
    pids+=("$!")
    camera_topic=/camera/image_raw/compressed
fi

if [[ -n $camera_topic ]]; then
    printf 'Waiting for a camera frame on %s.\n' "$camera_topic"
    if timeout 35s ros2 topic echo "$camera_topic" --once --field header \
        >"$output/camera-probe.log" 2>&1; then
        timeout --signal=INT --kill-after=10s "$((duration + 15))" \
            ros2 bag record -o "$output/camera-bag" "$camera_topic" \
            >"$output/camera.log" 2>&1 &
        camera_pid=$!
    else
        printf 'Camera frame unavailable. Running audio and LiDAR only.\n' | tee "$output/camera.log"
    fi
elif command -v rpicam-vid >/dev/null; then
    rpicam-vid --nopreview -t "$((duration + 10))s" -o "$output/video.h264" \
        >"$output/camera.log" 2>&1 &
    camera_pid=$!
else
    printf 'Camera capture unavailable. Running audio and LiDAR only.\n' | tee "$output/camera.log"
fi
[[ -z $camera_pid ]] || pids+=("$camera_pid")

printf 'Recording %s seconds using %s.\n' "$duration" "$audio_device"
arecord -D "$audio_device" -f S32_LE -r 16000 -c 2 -d "$((duration + 10))" \
    "$output/audio.wav" >"$output/audio.log" 2>&1 &
audio_pid=$!
pids+=("$audio_pid")

start=$SECONDS
for ((next_report = 0; SECONDS - start < duration;)); do
    if ! kill -0 "$audio_pid" "$lidar_pid" 2>/dev/null; then
        printf 'Audio or LiDAR monitoring exited early. See %s.\n' "$output" >&2
        exit 1
    fi
    elapsed=$((SECONDS - start))
    power=$(vcgencmd get_throttled 2>&1 || true)
    temp=$(vcgencmd measure_temp 2>&1 || true)
    printf '%s %s %s\n' "$(date -Is)" "$power" "$temp" >>"$output/power.log"
    if ((elapsed >= next_report)); then
        scan=$(awk '/average rate:/ {line=$0} END {print line}' "$output/lidar-hz.log")
        printf '%3ds / %ss | %s | %s | %s\n' "$elapsed" "$duration" "$power" "$temp" "${scan:-waiting for scan rate}"
        next_report=$((elapsed + 15))
    fi
    sleep 5
done

wait "$audio_pid"
if [[ -n $camera_pid ]]; then
    camera_status=0
    wait "$camera_pid" || camera_status=$?
    if ((camera_status != 0 && camera_status != 124)); then
        printf 'Camera capture failed (%s). See %s/camera.log.\n' "$camera_status" "$output" >&2
    fi
fi
printf 'Capture window complete. Review recordings and logs in %s.\n' "$output"
