"""An isolated waypoint gym using Skala's tracked dynamics and selected floor layout."""
import atexit
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, ExecuteProcess, OpaqueFunction
from launch.actions import RegisterEventHandler, SetEnvironmentVariable
from launch.event_handlers import OnProcessExit
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def start(context):
    share = Path(get_package_share_directory('skala_sim'))
    rate = float(LaunchConfiguration('rate').perform(context))
    port = int(LaunchConfiguration('port').perform(context))
    body_port = int(LaunchConfiguration('body_port').perform(context))
    body_bind = LaunchConfiguration('body_bind').perform(context)
    body_mode = LaunchConfiguration('body_mode').perform(context)
    body_id = LaunchConfiguration('body_id').perform(context)
    operator_bind = LaunchConfiguration('operator_bind').perform(context)
    if operator_bind == 'auto':
        operator_bind = '127.0.0.1' if body_port else '0.0.0.0'
    scenario = LaunchConfiguration('scenario').perform(context)
    world = ET.parse(share / 'worlds/skala_lab.sdf')
    root = world.getroot().find('world')
    for obj in root.findall('model'):
        if obj.get('name') not in {'floor', 'front_wall', 'back_wall', 'left_wall', 'right_wall'}:
            root.remove(obj)
    marker_default = scenario == 'visible'
    layout = 'open' if marker_default else scenario
    specs = json.loads((share / 'gym/markers.json').read_text())
    model = ET.SubElement(root, 'model', name='gym_marker')
    ET.SubElement(model, 'static').text = 'true'
    ET.SubElement(model, 'pose').text = '1 0.15 0.11 0 0 0' if marker_default else '0 0 -2 0 0 0'
    link = ET.SubElement(model, 'link', name='panel')
    visual = ET.SubElement(link, 'visual', name='face')
    box = ET.SubElement(ET.SubElement(visual, 'geometry'), 'box')
    ET.SubElement(box, 'size').text = f"0.005 {specs['width']} {specs['height']}"
    material = ET.SubElement(visual, 'material')
    for channel in ('ambient', 'diffuse', 'emissive'):
        ET.SubElement(material, channel).text = '1 0 1 1'
    if layout != 'open':
        layouts = json.loads((share / 'gym/layouts.json').read_text())
        for index, wall in enumerate(layouts[layout]['walls']):
            model = ET.SubElement(root, 'model', name=f'gym_wall_{index}')
            ET.SubElement(model, 'static').text = 'true'
            ET.SubElement(model, 'pose').text = f"{wall['x']} {wall['y']} 0.45 0 0 0"
            link = ET.SubElement(model, 'link', name='wall')
            for tag in ('collision', 'visual'):
                part = ET.SubElement(link, tag, name=tag)
                box = ET.SubElement(ET.SubElement(part, 'geometry'), 'box')
                ET.SubElement(box, 'size').text = f"{wall['w']} {wall['h']} 0.9"
    root.find('physics/real_time_factor').text = str(rate)
    directory = TemporaryDirectory(prefix='skala-gym-')
    atexit.register(directory.cleanup)
    path = Path(directory.name) / 'gym.sdf'
    world.write(path, encoding='utf-8', xml_declaration=True)

    server = ExecuteProcess(cmd=['gz', 'sim', '-s', '-r', '--headless-rendering', str(path)],
                            output='screen')
    params = {'bind_address': operator_bind, 'port': port, 'requested_rate': rate, 'scenario': layout,
              'marker_default': marker_default, 'body_port': body_port, 'body_bind': body_bind,
              'body_mode': body_mode}
    if body_id:
        if not body_port:
            raise ValueError('body_id requires a body port')
        # Avoid interpreting configured names such as "001" as YAML numbers.
        params['body_id'] = ParameterValue(body_id, value_type=str)
    bridge = Node(package='skala_sim', executable='visible_gym', output='screen', parameters=[params])
    pose_topic = 'odom'
    topics = ['/world/skala_lab/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
              f'/skala/{pose_topic}@nav_msgs/msg/Odometry[gz.msgs.Odometry',
              '/skala/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist']
    remaps = [('/world/skala_lab/clock', '/clock'), (f'/skala/{pose_topic}', f'/sim/{pose_topic}'),
              ('/skala/cmd_vel', '/sim/internal/cmd_vel')]
    topics.extend(['/skala/camera/image@sensor_msgs/msg/Image[gz.msgs.Image',
                   '/skala/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo'])
    remaps.extend([('/skala/camera/image', '/sim/camera/image_raw'),
                   ('/skala/camera/camera_info', '/sim/camera/camera_info')])
    topics.extend(['/skala/ground_truth/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
                   '/skala/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan'])
    remaps.extend([('/skala/ground_truth/odom', '/sim/ground_truth/odom'), ('/skala/scan', '/sim/scan')])
    topics.append('/skala/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model')
    remaps.append(('/skala/joint_states', '/sim/joint_states'))
    for axis in ('pan', 'tilt'):
        target = f'/skala/camera_{axis}_joint/cmd_pos'
        topics.append(target + '@std_msgs/msg/Float64]gz.msgs.Double')
        remaps.append((target, f'/sim/internal/{axis}'))
    def shutdown(event, context):
        if not context.is_shutdown:
            return [EmitEvent(event=Shutdown(reason='The waypoint gym process exited'))]
        return []

    return [
        SetEnvironmentVariable('GZ_SIM_RESOURCE_PATH', str(share / 'models')),
        SetEnvironmentVariable('GZ_PARTITION', 'skala_waypoint_gym'),
        SetEnvironmentVariable('GZ_IP', '127.0.0.1'),
        SetEnvironmentVariable('LIBGL_ALWAYS_SOFTWARE', '1'),
        SetEnvironmentVariable('LP_NUM_THREADS', '2'),
        RegisterEventHandler(OnProcessExit(target_action=server, on_exit=shutdown)),
        RegisterEventHandler(OnProcessExit(target_action=bridge, on_exit=shutdown)),
        server,
        Node(package='ros_gz_bridge', executable='parameter_bridge', output='screen',
             arguments=topics, remappings=remaps),
        Node(package='skala_sim', executable='command_guard', output='screen'),
        bridge,
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('rate', default_value='1', choices=['1', '2', '4', '8']),
        DeclareLaunchArgument('port', default_value='18768'),
        DeclareLaunchArgument('body_port', default_value='0'),
        DeclareLaunchArgument('body_id', default_value='', description='Stable name for body memory'),
        DeclareLaunchArgument('body_mode', default_value='pulse', choices=['pulse', 'direct']),
        DeclareLaunchArgument('body_bind', default_value='127.0.0.1'),
        DeclareLaunchArgument('operator_bind', default_value='auto'),
        DeclareLaunchArgument('scenario', default_value='open', choices=['open', 'doorway', 'offset', 'visible', 'generated']),
        OpaqueFunction(function=start),
    ])
