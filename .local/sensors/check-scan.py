"""Assess a bounded sample of already-published scans on the robot's ROS domain."""
import json
import math
from pathlib import Path
from statistics import median
import sys
import time

import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan

def main(path):
    rows = []
    rclpy.init(args=[])
    node = rclpy.create_node('skala_stationary_lidar_check')
    def scan(msg):
        finite = [v for v in msg.ranges if math.isfinite(v) and msg.range_min <= v <= msg.range_max]
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        rows.append(dict(stamp=stamp, frame=msg.header.frame_id, bins=len(msg.ranges),
                         returns=len(finite), closest_m=min(finite, default=None), farthest_m=max(finite, default=None),
                         start_rad=msg.angle_min, increment_rad=msg.angle_increment))
    node.create_subscription(LaserScan, '/scan', scan, qos_profile_sensor_data)
    start = time.monotonic()
    report = start
    try:
        while len(rows) < 40 and time.monotonic() - start < 25:
            rclpy.spin_once(node,timeout_sec=0.25)
            if time.monotonic() - report >= 4:
                print(f'{len(rows)} scans received', flush=True)
                report=time.monotonic()
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    edges = [b['stamp'] - a['stamp'] for a,b in zip(rows, rows[1:])]
    ok = len(rows)>=10 and edges and all(x>0 for x in edges) and all(x['returns'] and x['increment_rad']>0 and x['bins'] for x in rows)
    summary=dict(passed=bool(ok), scans=len(rows), rate_hz=round(1/median(edges),2) if edges and min(edges)>0 else None)
    if rows:
        summary.update(frame=rows[-1]['frame'], median_valid_returns=median(x['returns'] for x in rows), total_bins=rows[-1]['bins'])
    path.write_text(json.dumps({'summary':summary,'scans':rows},indent=2)+'\n')
    print(summary,flush=True)
    return 0 if ok else 1

if __name__=='__main__': 
    sys.exit(main(Path(sys.argv[1])))
