"""Place a visual marker in the track gym. Only the world tests physical arrival."""
import base64
import json
import math
from pathlib import Path
import subprocess

from ament_index_python.packages import get_package_share_directory
import rclpy
from rclpy.qos import qos_profile_sensor_data
from nav_msgs.msg import Odometry
from sensor_msgs.msg import CameraInfo, Image

from skala_sim.gym_bridge import RequestError, WaypointGym, number, serve


class VisibleGym(WaypointGym):
    def __init__(self, share):
        super().__init__(share)
        self.marker_default = self.declare_parameter('marker_default', False).value
        self.marker = None
        self.marker_reached = False
        self.resetting_robot = False
        self.truth_heading = 0.
        layouts = json.loads((share / 'gym/layouts.json').read_text())
        self.layout_spec = layouts['generated'] if self.scenario == 'generated' else None
        self.image = self.info = self.truth = None
        self.image_time = -1.
        panel = json.loads((share / 'gym/markers.json').read_text())
        self.height = panel['height']
        self.arrival_radius = panel['arrival_radius_m']
        self.origin = json.loads((share / 'models/skala/geometry.json').read_text())['camera_origin_m'][:2]
        self.create_subscription(Image, '/sim/camera/image_raw', self.on_image, qos_profile_sensor_data)
        self.create_subscription(CameraInfo, '/sim/camera/camera_info', self.on_info, qos_profile_sensor_data)
        self.create_subscription(Odometry, '/sim/ground_truth/odom', self.on_truth, qos_profile_sensor_data)
        self.post_routes.update({'/api/gym/place': self.place, '/api/gym/camera': self.frame,
                                 '/api/gym/configure': self.configure})
        self.get_routes['/api/gym/camera'] = self.frame

    def on_truth(self, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        point = (p.x, p.y)
        with self.changed:
            if self.marker is not None and not self.marker_reached and not self.resetting_robot:
                start = self.truth or point
                dx, dy = point[0]-start[0], point[1]-start[1]
                length_sq = dx*dx + dy*dy
                mx, my = self.marker[0]-start[0], self.marker[1]-start[1]
                t = max(0., min(1., (mx*dx+my*dy)/length_sq)) if length_sq else 0.
                self.marker_reached = math.hypot(mx-t*dx, my-t*dy) <= self.arrival_radius
            self.truth = point
            self.truth_heading = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))

    def on_info(self, msg):
        with self.changed:
            self.info = msg

    def on_image(self, msg):
        with self.changed:
            self.image = msg
            self.image_time = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
            self.changed.notify_all()

    def state(self):
        with self.changed:
            return {**super().state(), 'marker_camera': True, 'marker_default': self.marker_default,
                    'marker_reached': self.marker_reached, 'layout_spec': self.layout_spec, 'can_configure': True,
                    'observer_pose': dict(x=self.truth[0], y=self.truth[1], heading=self.truth_heading) if self.truth else None,
                    'scene_api_version': 5}

    def configure(self, data):
        reset = data.get('reset', False)
        layout = data.get('layout')
        if type(reset) is not bool or (layout is None and not reset):
            raise RequestError(400, 'Expected a layout or a robot reset.')
        with self.changed:
            token = data.get('session')
            self.require_owner(token)
            if self.in_action or self.direct.active or not self.truth:
                raise RequestError(409, 'Wait for a settled robot before changing the floor.')
            poses = []
            if layout is not None:
                if self.scenario != 'generated' or not isinstance(layout, dict):
                    raise RequestError(400, 'Use the generated floor to place obstacles.')
                seed, walls = layout.get('seed'), layout.get('walls')
                if type(seed) is not int or not 0 <= seed <= 0xffffffff or not isinstance(walls, list) or len(walls) != 4:
                    raise RequestError(400, 'Invalid generated floor.')
                canonical = []
                for i, wall in enumerate(walls):
                    if not isinstance(wall, dict):
                        raise RequestError(400, 'Invalid generated wall.')
                    x, y, w, h = (number(wall, k) for k in ('x', 'y', 'w', 'h'))
                    if sorted((w, h)) != [.16, 1.15] or max(abs(x), abs(y)) > 2:
                        raise RequestError(400, 'Invalid generated wall geometry.')
                    for px, py in [(0, 0), (0, 0) if reset else self.truth]:
                        if math.hypot(max(abs(px-x)-w/2, 0), max(abs(py-y)-h/2, 0)) <= .24:
                            raise RequestError(409, 'Generated wall overlaps the robot or its start.')
                    if any(abs(x-u['x']) < (w+u['w'])/2+.32 and abs(y-u['y']) < (h+u['h'])/2+.32 for u in canonical):
                        raise RequestError(400, 'Generated walls need a traversable gap.')
                    canonical.append(dict(x=x, y=y, w=w, h=h))
                    angle = 0 if w > h else math.pi/2
                    poses.append(f'pose {{name:"gym_wall_{i}" position:{{x:{x} y:{y} z:.45}} '
                                 f'orientation:{{z:{math.sin(angle/2)} w:{math.cos(angle/2)}}}}}')
                layout = {'seed':seed, 'label':f'Generated floor · {seed}', 'start':{'x':0,'y':0,'heading':0}, 'walls':canonical}
            if reset:
                poses.append('pose {name:"skala" position:{x:0 y:0 z:.022411} orientation:{w:1}}')
            self.in_action = True
            self.resetting_robot = reset
        # Keep receiving stamped sensor observations while Gazebo applies the
        # pose vector. Use the clock at acknowledgment as the freshness boundary.
        try:
            try:
                result = subprocess.run(['gz','service','-s','/world/skala_lab/set_pose_vector',
                    '--reqtype','gz.msgs.Pose_V','--reptype','gz.msgs.Boolean','--timeout','2500',
                    '--req',' '.join(poses)], capture_output=True, text=True, timeout=4)
            except (OSError, subprocess.TimeoutExpired) as error:
                raise RequestError(503, 'Gazebo scene change timed out.') from error
            if result.returncode or 'data: true' not in result.stdout:
                raise RequestError(503, 'Gazebo could not apply the scene change.')
            with self.changed:
                if layout is not None:
                    self.layout_spec = layout
                applied = self.sim_time
                def settled():
                    state = self.state()
                    fresh = (state['scan_time'] if self.lidar else self.sim_time) or 0
                    return self.owner != token or (fresh > applied + .4 and
                           (not reset or math.hypot(*self.truth) < .035))
                if not self.changed.wait_for(settled, timeout=5):
                    raise RequestError(503, 'Waiting for observations of the new scene.')
                self.require_owner(token)
                if reset:
                    self.marker_reached = bool(self.marker and math.dist(self.marker, self.truth) <= self.arrival_radius)
                return self.state()
        finally:
            with self.changed:
                self.in_action = False
                self.resetting_robot = False
                self.changed.notify_all()

    def place(self, data):
        x, y = number(data, 'x'), number(data, 'y')
        if max(abs(x), abs(y)) > 2.85:
            raise RequestError(400, 'Place the marker on the training floor.')
        with self.changed:
            self.require_owner(data.get('session'))
            if self.in_action or self.direct.active or not self.truth:
                raise RequestError(409, 'Wait for a settled pose before placing the marker.')
            angle = math.atan2(y - self.truth[1], x - self.truth[0])
            request = (f'name: "gym_marker" position: {{x: {x} y: {y} z: {self.height / 2}}} '
                       f'orientation: {{z: {math.sin(angle / 2)} w: {math.cos(angle / 2)}}}')
            try:
                result = subprocess.run(['gz', 'service', '-s', '/world/skala_lab/set_pose',
                    '--reqtype', 'gz.msgs.Pose', '--reptype', 'gz.msgs.Boolean', '--timeout', '2500',
                    '--req', request], capture_output=True, text=True, timeout=4)
            except (OSError, subprocess.TimeoutExpired) as error:
                raise RequestError(503, 'Gazebo marker placement timed out.') from error
            if result.returncode or 'data: true' not in result.stdout:
                raise RequestError(503, 'Gazebo could not place the marker.')
            self.marker = (x, y)
            self.marker_reached = math.dist(self.marker, self.truth) <= self.arrival_radius
            return {'placed': True}

    def frame(self, data=None):
        with self.changed:
            token = data.get('session') if data is not None else None
            if data is not None:
                self.require_owner(token)
            # Render after the placement or settled pulse. A cached frame may show
            # the previous target or an earlier heading.
            after = self.sim_time + .20
            if not self.changed.wait_for(lambda: (data is not None and self.owner != token) or
                    (self.image_time > after and self.info is not None), timeout=5):
                raise RequestError(503, 'Waiting for a fresh Gazebo camera observation.')
            if data is not None:
                self.require_owner(token)
            image, info = self.image, self.info
        if (image.encoding != 'rgb8' or image.step != image.width * 3
                or (image.width, image.height) != (info.width, info.height)
                or min(info.k[0], info.k[4]) <= 0):
            raise RequestError(503, 'The camera image and calibration are incompatible.')
        return {'width': image.width, 'height': image.height, 'fx': info.k[0], 'fy': info.k[4],
                'cx': info.k[2], 'origin': self.origin, 'rgb': base64.b64encode(image.data).decode('ascii')}


def main():
    rclpy.init()
    share = Path(get_package_share_directory('skala_sim'))
    node = VisibleGym(share)
    serve(node, share, node.close)
