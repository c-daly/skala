#!/usr/bin/env python3
"""Subscribe to the robot's Foxglove bridge and check real ROS 2 sensor messages.

Requires a sourced ROS Jazzy environment, foxglove_msgs, Pillow and websocket-client.
Use --url ws://localhost:18767 to test through the desktop SSH tunnel.
Only scalar observations, identifiers and transport statistics go into the receipt.
"""

import argparse
import io
import json
import math
import struct
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import websocket
from PIL import Image
from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message


TOPICS = {
    "/camera/image_raw/compressed": "sensor_msgs/msg/CompressedImage",
    "/camera/camera_info": "sensor_msgs/msg/CameraInfo",
    "/scan": "sensor_msgs/msg/LaserScan",
    "/audio/raw": "foxglove_msgs/msg/RawAudio",
    "/imu/data": "sensor_msgs/msg/Imu",
    "/imu/linear_accel_mps2": "geometry_msgs/msg/Vector3Stamped",
    "/imu/magnetic_field": "sensor_msgs/msg/MagneticField",
    "/diagnostics": "diagnostic_msgs/msg/DiagnosticArray",
}
# Foxglove v1 server MessageData: opcode, subscription ID, publish time, CDR.
FRAME = struct.Struct("<BIQ")


def require(condition, description):
    if not condition:
        raise ValueError(description)


def vector_norm(v):
    norm = math.hypot(v.x, v.y, v.z)
    require(math.isfinite(norm), "nonfinite vector")
    return norm


def observe(topic, msg):
    """Return the ROS timestamp and decoded, non-payload observations."""
    if topic == "/audio/raw":
        require(msg.format == "pcm-s16" and msg.number_of_channels == 2,
                "expected stereo signed 16-bit PCM")
        require(msg.sample_rate > 0 and len(msg.data) > 0 and len(msg.data) % 4 == 0,
                "invalid PCM block length or sample rate")
        pcm = memoryview(msg.data).cast("h")
        stamp = msg.timestamp
        details = dict(sample_rate_hz=msg.sample_rate, channels=msg.number_of_channels,
                       frames=len(msg.data) // 4,
                       peak_abs_per_channel=[max(map(abs, pcm[i::2])) for i in (0, 1)])
    elif topic == "/diagnostics":
        status = next((s for s in msg.status if s.name == "BNO085 IMU"), None)
        if status is None:
            return None
        stamp = msg.header.stamp
        details = dict(hardware_id=status.hardware_id, level=int(status.level[0]),
                       status=status.message, values={kv.key: kv.value for kv in status.values})
    else:
        stamp = msg.header.stamp
        require(bool(msg.header.frame_id), "empty frame_id")
        details = dict(frame_id=msg.header.frame_id)
        if topic == "/camera/image_raw/compressed":
            require(any(fmt in msg.format.lower() for fmt in ("jpg", "jpeg")) and len(msg.data) > 4
                    and msg.data[:2].tobytes() == b"\xff\xd8"
                    and msg.data[-2:].tobytes() == b"\xff\xd9", "invalid JPEG framing")
            details.update(format=msg.format, jpeg_bytes=len(msg.data))
        elif topic == "/camera/camera_info":
            require(msg.width > 0 and msg.height > 0, "invalid camera dimensions")
            details.update(width=msg.width, height=msg.height, calibrated=bool(msg.k[0] > 0))
        elif topic == "/scan":
            hits = sum(math.isfinite(r) and msg.range_min <= r <= msg.range_max for r in msg.ranges)
            require(hits > 0 and msg.range_max > msg.range_min, "scan has no in-range returns")
            details.update(rays=len(msg.ranges), in_range_returns=hits)
        elif topic == "/imu/data":
            details.update(angular_speed_rad_s=vector_norm(msg.angular_velocity),
                           accel_norm_m_s2=vector_norm(msg.linear_acceleration),
                           orientation_available=bool(msg.orientation_covariance[0] != -1))
            if details["orientation_available"]:
                q = msg.orientation
                norm = math.hypot(q.x, q.y, q.z, q.w)
                require(0.98 <= norm <= 1.02, "invalid orientation quaternion")
                details["quaternion_norm"] = norm
        elif topic == "/imu/linear_accel_mps2":
            details["accel_norm_m_s2"] = vector_norm(msg.vector)
        elif topic == "/imu/magnetic_field":
            details["field_norm_tesla"] = vector_norm(msg.magnetic_field)
    require(0 <= stamp.nanosec < 1_000_000_000 and stamp.sec > 0, "invalid ROS timestamp")
    return stamp.sec * 1_000_000_000 + stamp.nanosec, details


def check(url, seconds, topics):
    stats = {t: dict(schema=TOPICS[t], advertised=False, messages=0, valid=0,
                     nonadvancing_stamps=0, max_stamp_gap_s=0.0) for t in topics}
    classes = {t: get_message(TOPICS[t]) for t in topics}
    sock = websocket.create_connection(url, subprotocols=["foxglove.sdk.v1"], timeout=5)
    subscriptions = {}
    start = time.monotonic()
    next_progress = start + 3
    try:
        while (remaining := start + seconds - time.monotonic()) > 0:
            if time.monotonic() >= next_progress:
                print("Valid messages", {t: s["valid"] for t, s in stats.items()},
                      file=sys.stderr, flush=True)
                next_progress += 3
            sock.settimeout(min(1.0, remaining))
            try:
                frame = sock.recv()
            except websocket.WebSocketTimeoutException:
                continue
            if isinstance(frame, str):
                require(bool(frame), "bridge closed the connection")
                message = json.loads(frame)
                if message["op"] == "advertise":
                    pending = []
                    for channel in message["channels"]:
                        topic, channel_id = channel["topic"], channel["id"]
                        if topic not in stats or channel_id in subscriptions:
                            continue
                        require(channel["encoding"] == "cdr" and channel["schemaName"] == TOPICS[topic],
                                f"unexpected encoding or schema on {topic}")
                        subscriptions[channel_id] = topic
                        stats[topic]["advertised"] = True
                        pending.append(dict(id=channel_id, channelId=channel_id))
                    if pending:
                        sock.send(json.dumps(dict(op="subscribe", subscriptions=pending)))
                elif message["op"] == "unadvertise":
                    for channel_id in message["channelIds"]:
                        subscriptions.pop(channel_id, None)
                continue
            if not frame or frame[0] != 1:
                continue
            require(len(frame) > FRAME.size, "truncated Foxglove MessageData")
            _, sub_id, _ = FRAME.unpack_from(frame)
            topic = subscriptions.get(sub_id)
            if topic is None:
                continue
            row = stats[topic]
            try:
                msg = deserialize_message(frame[FRAME.size:], classes[topic])
                observed = observe(topic, msg)
                if observed is None:
                    continue
                stamp, details = observed
                if topic == "/camera/image_raw/compressed" and not row["valid"]:
                    with Image.open(io.BytesIO(msg.data)) as image:
                        image.load()
                        row["decoded_image_dimensions"] = list(image.size)
            except (ValueError, RuntimeError, OSError) as exc:
                row["last_decode_error"] = str(exc)
                row["messages"] += 1
                continue
            row["messages"] += 1
            elapsed = round(time.monotonic() - start, 3)
            if row["valid"]:
                gap = (stamp - row["last_stamp_ns"]) / 1e9
                if gap <= 0:
                    row["nonadvancing_stamps"] += 1
                row["max_stamp_gap_s"] = max(gap, row["max_stamp_gap_s"])
            else:
                row["first_stamp_ns"] = stamp
                row["first_arrival_s"] = elapsed
            row.update(valid=row["valid"] + 1, last_stamp_ns=stamp, latest=details,
                       last_arrival_s=elapsed, last_stamp_age_s=round((time.time_ns() - stamp) / 1e9, 4))
    finally:
        sock.close(timeout=1)
    for row in stats.values():
        if row["valid"] >= 2 and row["last_stamp_ns"] > row["first_stamp_ns"]:
            row["source_rate_hz"] = round((row["valid"] - 1) * 1e9 /
                                          (row["last_stamp_ns"] - row["first_stamp_ns"]), 2)
        row["passed"] = (row["valid"] >= 2 and row["messages"] == row["valid"]
                         and row["nonadvancing_stamps"] == 0 and seconds - row["last_arrival_s"] < 2)
    return dict(utc=datetime.now(timezone.utc).isoformat(), url=url,
                protocol="foxglove.sdk.v1", window_seconds=seconds, topics=stats,
                passed=all(r["passed"] for r in stats.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="ws://127.0.0.1:8765")
    parser.add_argument("--seconds", type=int, default=10, choices=range(1, 121), metavar="1..120")
    parser.add_argument("--topic", action="append", choices=TOPICS, help="repeat to select streams")
    parser.add_argument("--output", type=Path, help="create a JSON receipt")
    args = parser.parse_args()
    result = check(args.url, args.seconds, args.topic or TOPICS)
    report = json.dumps(result, indent=2, allow_nan=False)
    print(report)
    if args.output:
        with args.output.open("x") as f:
            f.write(report + "\n")
    return int(not result["passed"])


if __name__ == "__main__":
    sys.exit(main())
