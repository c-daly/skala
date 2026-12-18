import json
import time
import rclpy
from pathlib import Path
from diagnostic_msgs.msg import DiagnosticArray
from sensor_msgs.msg import JointState
from rclpy.qos import qos_profile_sensor_data
from rclpy.node import Node

class Observer(Node):
    def __init__(self, file):
        super().__init__('openrb_bench_observer')
        self.file = file
        self.last = None
        self.create_subscription(DiagnosticArray, '/diagnostics', self.status, 10)
        self.create_subscription(JointState, '/skala/drive/joint_states', self.joint, qos_profile_sensor_data)

    def record(self, row):
        self.file.write(json.dumps([round(time.monotonic(), 3), *row])+'\n')
        self.file.flush()

    def joint(self, msg):
        self.record(['encoder', list(msg.name), list(msg.position), list(msg.velocity)])

    def status(self, msg):
        for entry in msg.status:
            if entry.name not in ('Track drive', 'right_track_motor', 'left_track_motor'):
                continue
            fields = {v.key:v.value for v in entry.values}
            self.record(['status', entry.name, entry.message, fields])
            if entry.name == 'Track drive':
                state=(entry.message, fields.get('phase'), fields.get('centered_and_released'), fields.get('gamepad_open'))
                if state != self.last:
                    print('Drive',state,flush=True)
                    self.last=state

rclpy.init(args=[])
with Path(__file__).with_name('observations.jsonl').open('w') as f:
    node = Observer(f)
    deadline = time.monotonic()+480
    while rclpy.ok() and time.monotonic()<deadline:
        rclpy.spin_once(node, timeout_sec=0.3)
    node.destroy_node()
    rclpy.try_shutdown()
