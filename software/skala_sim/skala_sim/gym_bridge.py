"""Serve the waypoint gym through one exclusive lease on the Gazebo command guard."""
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import mimetypes
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import urlsplit

import rclpy
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import JointState, LaserScan
from std_msgs.msg import Float64, String

from skala_sim.scan_sync import ScanOdometry
from skala_sim.gym_protocol import RequestError, number
from skala_sim.direct_control import DirectControl, DRIVE_LEASE_S, velocity


class WaypointGym(Node):
    index = 'index.html'

    def __init__(self, share):
        super().__init__('skala_waypoint_gym')
        config = json.loads((share / 'config/parameters.json').read_text())
        geometry = json.loads((share / 'models/skala/geometry.json').read_text())
        tracks = geometry['track_bounds']
        self.spacing = abs(tracks['left_track']['origin_m'][1] - tracks['right_track']['origin_m'][1])
        self.max_linear = config['maximum_linear_speed_m_s']
        self.max_angular = config['maximum_angular_speed_rad_s']
        self.direct = DirectControl(geometry, self.spacing, self.max_linear, self.max_angular)
        self.command_timeout = config['command_timeout_s']
        self.last_refresh = -math.inf
        self.requested_rate = self.declare_parameter('requested_rate', 1.0).value
        self.scenario = self.declare_parameter('scenario', 'open').value
        self.lidar = self.scenario != 'open'
        self.scan_odometry = ScanOdometry()
        self.sensor_origin = dict(zip(('x', 'y'), geometry['lidar_origin_m'][:2]), yaw=0.0)
        self.changed = threading.Condition()
        self.drive = self.create_publisher(Twist, '/sim/gym/cmd_vel', 10)
        self.head = {axis: self.create_publisher(Float64, '/sim/gym/head/' + axis, 1)
                     for axis in ('pan', 'tilt')}
        self.create_subscription(JointState, '/sim/joint_states', self.on_joints, qos_profile_sensor_data)
        self.create_timer(.05, self.refresh_direct, clock=Clock(clock_type=ClockType.STEADY_TIME))
        self.select = self.create_publisher(String, '/sim/control_mode', 10)
        self.create_subscription(String, '/sim/control_mode/state', self.on_mode, 1)
        self.create_subscription(Twist, '/sim/internal/cmd_vel', self.on_applied, 1)
        pose_topic = '/sim/odom' if self.lidar else '/sim/ground_truth/odom'
        self.create_subscription(Odometry, pose_topic, self.on_pose, qos_profile_sensor_data)
        if not self.lidar:
            self.create_subscription(Odometry, '/sim/odom', self.on_encoder, qos_profile_sensor_data)
        self.create_subscription(LaserScan, '/sim/scan', self.on_scan, qos_profile_sensor_data)
        self.create_timer(0.5, self.expire)
        self.mode = 'unknown'
        self.pose = None
        self.sim_time = 0.0
        self.pose_wall = self.mode_wall = -math.inf
        self.rate_wall = self.rate_time = None
        self.rate = None
        self.applied = None
        self.ack_count = 0
        self.speed = self.turn_rate = 0.0
        self.owner = None
        self.lease_tag = None
        self.disconnected: Callable[[], bool] | None = None
        self.last_activity = -math.inf
        self.sequence = 0
        self.in_action = False
        self.last_reply = None
        self.get_routes = {'/api/gym/state': self.state, '/api/gym/controls': self.controls}
        self.post_routes = {'/api/gym/start': self.start, '/api/gym/stop': self.stop,
                            '/api/gym/action': self.action, '/api/gym/command': self.command}

    def close(self):
        with self.changed:
            self.release()

    def _clear_owner(self) -> None:
        self.direct.clear()
        self.owner = None
        self.lease_tag = None
        self.disconnected = None

    def on_mode(self, msg):
        with self.changed:
            if self.mode == 'gym' and msg.data != 'gym':
                self._clear_owner()
            self.mode = msg.data
            self.mode_wall = time.monotonic()
            self.changed.notify_all()

    def on_applied(self, msg):
        with self.changed:
            self.applied = (msg.linear.x, msg.angular.z)
            self.ack_count += 1
            self.changed.notify_all()

    def on_pose(self, msg):
        point, q = msg.pose.pose.position, msg.pose.pose.orientation
        yaw = math.atan2(2 * (q.w*q.z + q.x*q.y), 1 - 2 * (q.y*q.y + q.z*q.z))
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if not all(math.isfinite(v) for v in (point.x, point.y, yaw, stamp)):
            return
        with self.changed:
            now = time.monotonic()
            if self.rate_wall is None or stamp < self.sim_time:
                if stamp < self.sim_time and self.owner is not None:
                    self.release()
                self.rate_wall, self.rate_time, self.rate = now, stamp, None
            if now - self.rate_wall >= 0.5:
                self.rate = (stamp - self.rate_time) / (now - self.rate_wall)
                self.rate_wall, self.rate_time = now, stamp
            self.pose = {'x': point.x, 'y': point.y, 'yaw': yaw, 'heading': yaw}
            if self.lidar:
                self._motion(msg, stamp)
                self.scan_odometry.add_pose(stamp, self.pose)
            self.speed = math.hypot(msg.twist.twist.linear.x, msg.twist.twist.linear.y)
            self.turn_rate = abs(msg.twist.twist.angular.z)
            self.sim_time, self.pose_wall = stamp, now
            self.changed.notify_all()

    def on_encoder(self, msg):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        yaw = math.atan2(2 * (q.w*q.z + q.x*q.y), 1 - 2 * (q.y*q.y + q.z*q.z))
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if all(math.isfinite(v) for v in (p.x, p.y, yaw, stamp)):
            with self.changed:
                self._motion(msg, stamp)
                self.scan_odometry.add_pose(stamp, {'x':p.x,'y':p.y,'heading':yaw})
                self.changed.notify_all()

    def _motion(self, msg: Odometry, stamp: float) -> None:
        # Only track odometry supplies body velocity, even on the open floor.
        if stamp != self.direct.odom_time:
            motion = (msg.twist.twist.linear.x, msg.twist.twist.angular.z)
            self.direct.motion = motion if all(map(math.isfinite, motion)) else None
            self.direct.odom_time, self.direct.odom_wall = stamp, time.monotonic()

    def on_joints(self, msg: JointState) -> None:
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        try:
            position = (msg.position[msg.name.index('camera_pan_joint')],
                        msg.position[msg.name.index('camera_tilt_joint')])
        except (ValueError, IndexError):
            return
        with self.changed:
            if stamp != self.direct.joint_time:
                self.direct.position = position if all(map(math.isfinite, position)) else None
                self.direct.joint_time, self.direct.joint_wall = stamp, time.monotonic()
                self.changed.notify_all()

    def on_scan(self, msg):
        # Body-relative bearings in counterclockwise order, starting straight ahead.
        if msg.angle_increment <= 0 or not msg.ranges:
            return
        scan = []
        for ray in range(36):
            offset = (ray * math.tau / 36 - msg.angle_min) % math.tau
            index = round(offset / msg.angle_increment)
            if index == len(msg.ranges) and offset > math.tau - msg.angle_increment * 0.51:
                index = 0
            value = msg.ranges[index] if index < len(msg.ranges) else math.inf
            scan.append(float(value) if math.isfinite(value) and msg.range_min <= value <= msg.range_max else None)
        with self.changed:
            stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
            self.scan_odometry.add_scan(stamp, scan)
            self.changed.notify_all()

    def state(self):
        with self.changed:
            now = time.monotonic()
            ready = self.pose is not None and now - min(self.pose_wall, self.mode_wall) < 2.0
            scan_stamp, scan_pose, scan = self.scan_odometry.observation or (None, None, None)
            if self.lidar:
                ready = ready and scan_stamp is not None and 0 <= self.sim_time - scan_stamp <= .5
                ready = ready and sum(value is not None for value in scan) >= 6
            return {'backend': 'gazebo', 'ready': ready, 'running': bool(self.owner and self.mode == 'gym'),
                    'mode': self.mode, 'pose': scan_pose if self.lidar else self.pose, 'time': self.sim_time,
                    'scenario': self.scenario, 'pose_source': 'track odometry' if self.lidar else 'world pose',
                    'scan': scan if self.lidar else None, 'scan_time': scan_stamp, 'sensor_origin': self.sensor_origin,
                    'real_time_factor': self.rate, 'requested_rate': self.requested_rate,
                    'encoder_pose': scan_pose, 'discovery_scan': scan, 'last_sequence': self.sequence}

    def release(self):
        # All callers hold changed. A manual takeover already selected a new owner.
        if self.owner is not None and self.mode == 'gym':
            self.drive.publish(Twist())
            self.select.publish(String(data='stopped'))
        self._clear_owner()
        self.changed.notify_all()

    def expire(self):
        with self.changed:
            if self.owner and time.monotonic() - self.last_activity > 30:
                self.release()

    def start(self, data, *, disconnected: Callable[[], bool] | None = None):
        with self.changed:
            if data.get('control', 'pulse') not in ('direct', 'pulse'):
                raise RequestError(400, 'Expected pulse or direct control')
            direct = data.get('control') == 'direct'
            if direct and not self.direct_ready():
                raise RequestError(503, 'Waiting for fresh odometry, camera joints and range scan')
            if not self.state()['ready']:
                raise RequestError(503, 'Waiting for fresh Gazebo pose and drive mode')
            if self.owner:
                if (data.get('session') != self.owner or self.mode != 'gym'
                        or direct != self.direct.active):
                    raise RequestError(409, 'Another gym session owns the drive')
                self.last_activity = time.monotonic()
                return {**self.state(), 'session': self.owner, 'lease_tag': self.lease_tag}
            if self.mode != 'stopped' or self.in_action:
                raise RequestError(409, f'Stop the current drive mode before starting the gym ({self.mode})')
            token = secrets.token_urlsafe(24)
            self.owner = token
            self.disconnected = disconnected
            self.sequence, self.last_reply = 0, None
            self.last_activity = time.monotonic()
            self.select.publish(String(data='gym'))
            self.changed.wait_for(lambda: self.mode != 'stopped' or self.owner != token, timeout=3)
            if self.mode != 'gym' or self.owner != token:
                if self.owner == token:
                    self._clear_owner()
                raise RequestError(409, 'Gym drive was not enabled')
            if direct:
                if not self.direct_ready():
                    self.release()
                    raise RequestError(503, 'Direct control feedback expired')
                self.direct.start()
                # Observers can detect a different operator without seeing its session key.
                self.lease_tag = secrets.token_hex(8)
                self.last_refresh = time.monotonic()
            else:
                self._center_for_pulse(token)
            return {**self.state(), 'session': token, 'lease_tag': self.lease_tag}

    def _center_for_pulse(self, token: str) -> None:
        """Waypoint bearings assume a level, forward camera. Confirm it under this lease."""
        after = max(self.sim_time, self.direct.joint_time) + .10
        deadline = time.monotonic() + 3.0

        def centered() -> bool:
            position = self.direct.position
            return (position is not None and self.direct.joint_time >= after
                    and abs(self.direct.joint_time - self.sim_time) <= .5
                    and max(map(abs, position)) < .005)

        while True:
            self.require_owner(token)
            if (time.monotonic() >= deadline or not self.state()['ready']
                    or (self.disconnected is not None and self.disconnected())):
                self.release()
                raise RequestError(503, 'Pulse session could not confirm camera center')
            for publisher in self.head.values():
                publisher.publish(Float64(data=0.0))
            if self.changed.wait_for(lambda: self.owner != token or centered(), timeout=.1):
                self.require_owner(token)
                return

    def require_owner(self, token):
        if not self.owner or self.owner != token or self.mode != 'gym':
            raise RequestError(409, 'Gym session ended or another controller took over')

    def renew(self, token: str | None) -> None:
        with self.changed:
            self.require_owner(token)
            self.last_activity = time.monotonic()

    def direct_ready(self) -> bool:
        now = time.monotonic()
        capture = self.scan_odometry.observation
        return bool(self.state()['ready'] and now - self.mode_wall < self.command_timeout
                    and capture and 0 <= self.sim_time - capture[0] <= .5
                    and sum(value is not None for value in capture[2]) >= 6
                    and self.direct.ready(self.sim_time, now))

    def controls(self) -> dict:
        """Operator snapshot. Polling cannot acquire or renew a lease."""
        with self.changed:
            now = time.monotonic()
            return {'mode': self.mode, 'running': self.direct.active, 'ready': self.direct_ready(),
                    'lease_tag': self.lease_tag,
                    'source': 'body' if self.disconnected is not None else 'operator' if self.owner else None,
                    'time': self.sim_time, 'scenario': self.scenario, 'sequence': self.sequence,
                    'max_linear': self.max_linear, 'max_angular': self.max_angular,
                    'actuators': self.direct.actuators(), 'targets': self.direct.targets.copy(),
                    'velocity': self.direct.motion, 'position': self.direct.position,
                    'lease_s': DRIVE_LEASE_S,
                    'remaining_s': max(0., (self.direct.deadline or 0.) - now)}

    def _check_direct(self, now: float) -> None:
        if not self.direct.active:
            raise RequestError(409, 'Direct control requires its own session')
        if (self.owner is None or self.mode != 'gym' or self.direct.expired(now) or not self.direct_ready()
                or now - self.last_refresh >= self.command_timeout
                or (self.disconnected is not None and self.disconnected())):
            self.release()
            raise RequestError(409, 'Direct control lost feedback, connection or drive lease')

    def _publish_direct(self, now: float) -> None:
        message = Twist()
        message.linear.x, message.angular.z = self.direct.twist
        self.drive.publish(message)
        for axis, publisher in self.head.items():
            publisher.publish(Float64(data=float(self.direct.targets['camera_' + axis])))
        self.last_refresh = now

    def refresh_direct(self) -> None:
        """Renew the guard only while an authorized, live setpoint remains valid."""
        with self.changed:
            if not self.direct.active:
                return
            now = time.monotonic()
            try:
                self._check_direct(now)
            except RequestError:
                return
            self._publish_direct(now)

    def command(self, data: dict) -> dict:
        """Apply an ordered, possibly partial update from either client."""
        with self.changed:
            self.require_owner(data.get('session'))
            now = time.monotonic()
            self._check_direct(now)
            sequence = data.get('sequence')
            if type(sequence) is not int or sequence != self.sequence + 1:
                raise RequestError(409, 'Unexpected control sequence')
            self.direct.update(data.get('command'), now)
            self._publish_direct(now)
            self.last_activity, self.sequence = now, sequence
            return self.controls()

    def stop(self, data):
        with self.changed:
            self.require_owner(data.get('session'))
            self.release()
            self.changed.wait_for(lambda: self.mode != 'gym' and not self.in_action, timeout=3)
            if self.mode == 'gym' or self.in_action:
                raise RequestError(503, 'Timed out waiting for the gym stop acknowledgment')
            return self.state()

    def send_until(self, command, token, deadline, done):
        while not done():
            self.require_owner(token)
            # The body handler is inside action() and cannot read the next
            # request yet. Never renew drive on behalf of a departed client.
            if self.disconnected is not None and self.disconnected():
                raise RequestError(409, 'Body connection ended')
            self.last_activity = time.monotonic()
            if self.last_activity >= deadline or not self.state()['ready']:
                self.release()
                raise RequestError(503, 'Gazebo pose or command acknowledgment timed out')
            self.drive.publish(command)
            self.changed.wait(timeout=0.05)
        self.require_owner(token)

    def action(self, data):
        token, sequence = data.get('session'), data.get('sequence')
        left, right, duration = (number(data, field) for field in ('left', 'right', 'duration'))
        linear, angular = velocity(left, right, self.spacing)
        if not 0.05 <= duration <= 2 or abs(linear) > self.max_linear or abs(angular) > self.max_angular:
            raise RequestError(400, 'Requested pulse exceeds gym duration or drive limits')
        if type(sequence) is not int or sequence < 1:
            raise RequestError(400, 'An increasing integer action sequence is required')
        request = (sequence, left, right, duration)
        command = Twist()
        command.linear.x, command.angular.z = linear, angular
        with self.changed:
            self.require_owner(token)
            if self.direct.active:
                raise RequestError(409, 'A pulse requires a separate session')
            if self.last_reply and self.last_reply[0] == request:
                return self.last_reply[1]
            if self.in_action or sequence != self.sequence + 1:
                raise RequestError(409, 'Another action is pending or the sequence is stale')
            if not self.state()['ready']:
                raise RequestError(503, 'Gazebo pose or drive mode is stale')
            self.in_action = True
            initial = self.sim_time
            deadline = time.monotonic() + max(8.0, duration * 10)
            try:
                # Time pulses from a fresh guard acknowledgment. Its publish loop
                # uses wall time, while action durations refer to simulated seconds.
                prior = self.ack_count
                self.send_until(command, token, deadline,
                                lambda: self.ack_count > prior and self.applied == (linear, angular))
                began = self.sim_time
                self.send_until(command, token, deadline, lambda: self.sim_time - began >= duration)
                stopped, prior = Twist(), self.ack_count
                self.send_until(stopped, token, deadline,
                                lambda: self.ack_count > prior and self.applied == (0.0, 0.0))
                ended = self.sim_time
                # Include deceleration in the scored displacement. Allow bounded
                # residual slip and report whether the body actually settled.
                settled_time = None
                def finished():
                    nonlocal settled_time
                    settled = (self.sim_time > ended and self.speed <= .01 and self.turn_rate <= .02
                               or self.sim_time - ended >= 1.25)
                    if not settled:
                        settled_time = None
                        return False
                    if not self.lidar:
                        return True
                    if settled_time is None:
                        settled_time = self.sim_time
                    observation = self.scan_odometry.observation
                    return observation is not None and observation[0] >= settled_time
                self.send_until(stopped, token, deadline, finished)
                self.sequence = sequence
                reply = {**self.state(), 'elapsed': self.sim_time - initial, 'command_elapsed': ended - began,
                         'settled': self.speed <= .01 and self.turn_rate <= .02}
                self.last_reply = (request, reply)
                return reply
            finally:
                self.in_action = False
                if self.owner == token and self.mode == 'gym':
                    self.drive.publish(Twist())
                self.changed.notify_all()


def make_handler(node, root, port):
    hosts = {f'localhost:{port}', f'127.0.0.1:{port}', f'[::1]:{port}'}
    origins = {f'http://{host}' for host in hosts}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_body(self, status, body, content_type):
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def send_json(self, status, data):
            self.send_body(status, json.dumps(data, allow_nan=False).encode(), 'application/json')

        def do_GET(self):
            if self.headers.get('Host') not in hosts:
                return self.send_json(403, {'error': 'Local gym access only'})
            path = urlsplit(self.path).path
            if node.index == 'visible.html' and path in ('/index.html', '/visible.html'):
                self.send_response(302)
                self.send_header('Location', '/')
                self.end_headers()
                return
            if path in node.get_routes:
                try:
                    return self.send_json(200, node.get_routes[path]())
                except RequestError as error:
                    return self.send_json(error.code, {'error': str(error)})
            if path.startswith('/api/') or '..' in Path(path).parts:
                return self.send_json(404, {'error': 'Unknown gym resource'})
            file = root / (path.strip('/') or node.index)
            if not file.is_file():
                return self.send_json(404, {'error': 'Unknown gym resource'})
            content_type = mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
            self.send_body(200, file.read_bytes(), content_type)

        def do_POST(self):
            if self.headers.get('Host') not in hosts or self.headers.get('Origin') not in {None, *origins}:
                return self.send_json(403, {'error': 'Local gym access only'})
            routes = node.post_routes
            if self.path not in routes:
                return self.send_json(404, {'error': 'Unknown gym action'})
            if self.headers.get_content_type() != 'application/json':
                return self.send_json(415, {'error': 'Expected application/json'})
            try:
                size = int(self.headers.get('Content-Length', 0))
                if not 0 < size <= 2048:
                    raise ValueError('Invalid command size')
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError('Expected a command object')
                result = routes[self.path](data)
            except RequestError as error:
                return self.send_json(error.code, {'error': str(error)})
            except (ValueError, UnicodeError) as error:
                return self.send_json(400, {'error': str(error)})
            self.send_json(200, result)

    return Handler


def serve(node, share, before_shutdown=None):
    bind = node.declare_parameter('bind_address', '127.0.0.1').value
    port = node.declare_parameter('port', 18768).value
    body_port = node.declare_parameter('body_port', 0).value
    body_bind = node.declare_parameter('body_bind', '127.0.0.1').value
    body_mode = node.declare_parameter('body_mode', 'pulse').value
    body_server = None
    server = ThreadingHTTPServer((bind, port), make_handler(node, share / 'gym', port))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        if body_port:
            from skala_body.session import BodyServer
            from skala_sim.body_adapter import SimulatorBody, validate_body_id

            body_id = node.declare_parameter('body_id', Parameter.Type.STRING).value
            if body_id is not None:
                validate_body_id(body_id)
            body_server = BodyServer((body_bind, body_port),
                                     lambda: SimulatorBody(node, share, mode=body_mode, body_id=body_id))
            threading.Thread(target=body_server.serve_forever, daemon=True).start()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if body_server is not None:
            body_server.shutdown()
            body_server.server_close()
        if rclpy.ok() and before_shutdown is not None:
            before_shutdown()
        server.shutdown()
        server.server_close()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


def main():
    rclpy.init()
    share = Path(get_package_share_directory('skala_sim'))
    node = WaypointGym(share)
    serve(node, share, node.close)


if __name__ == '__main__':
    main()
