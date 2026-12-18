"""Measure three robot sensor topics together for ten seconds without saving payloads."""
import json
import math
import sys
import time
from pathlib import Path
from statistics import median

import rclpy
from foxglove_msgs.msg import RawAudio
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan, CompressedImage
from std_msgs.msg import Float64MultiArray

def stamp(t):
    return t.sec + t.nanosec * 1e-9

def main(output):
    rclpy.init(args=[])
    n = rclpy.create_node('skala_three_sensor_check')
    streams={'audio':[],'camera':[],'scan':[]}
    metrics=[]
    def audio(m):
        nframes=len(m.data)//4
        valid=m.number_of_channels==2 and m.sample_rate==16000 and nframes==320
        streams['audio'].append((time.monotonic(),stamp(m.timestamp),valid))
    def scan(m):
        valid=sum(math.isfinite(v) and m.range_min<=v<=m.range_max for v in m.ranges)
        streams['scan'].append((time.monotonic(),stamp(m.header.stamp),valid))
    def camera(m):
        streams['camera'].append((time.monotonic(),stamp(m.header.stamp),bytes(m.data[:2])==b'\xff\xd8'))
    n.create_subscription(RawAudio,'/audio/raw',audio,qos_profile_sensor_data)
    n.create_subscription(CompressedImage,'/camera/image_raw/compressed',camera,qos_profile_sensor_data)
    n.create_subscription(LaserScan,'/scan',scan,qos_profile_sensor_data)
    n.create_subscription(Float64MultiArray,'/audio/metrics',lambda msg: metrics.append((time.monotonic(),list(msg.data))),qos_profile_sensor_data)
    start=report=time.monotonic()
    begin=end=None
    try:
        while time.monotonic()-start<35:
            rclpy.spin_once(n,timeout_sec=.15)
            if begin is None and all(streams.values()):
                begin=max(v[0][0] for v in streams.values())+2
                end=begin+10
            if end and time.monotonic()>=end: break
            if time.monotonic()-report>=5:
                print({k:len(v) for k,v in streams.items()},flush=True)
                report=time.monotonic()
    finally:
        n.destroy_node()
        rclpy.try_shutdown()
    summary={}
    for k,v in streams.items():
        rows=[r for r in v if begin is not None and begin<=r[0]<end]
        steps=[b[1]-a[1] for a,b in zip(rows,rows[1:])]
        hz=round(len(steps)/sum(steps),2) if steps and min(steps)>0 else None
        summary[k]=dict(messages=len(rows), valid=sum(bool(x[2]) for x in rows), rate_hz=hz,
                        max_stamp_gap_s=round(max(steps),3) if steps else None)
    audio_windows=[d for t,d in metrics if begin is not None and begin<=t<end and len(d)>=8]
    result=dict(window_seconds=10, summary=summary, audio_windows=len(audio_windows))
    if audio_windows:
        result['median_stereo_rms_dbfs']=[round(median(w[i] for w in audio_windows),1) for i in (0,1)]
        result['max_stereo_clipped_fraction']=[max(w[i] for w in audio_windows) for i in (4,5)]
    print(result,flush=True)
    Path(output).write_text(json.dumps(result,indent=2)+'\n')
    return int(not all(v['messages']>=40 and v['rate_hz'] and v['valid']==v['messages'] for v in summary.values()))
if __name__=='__main__':
    sys.exit(main(sys.argv[1]))
