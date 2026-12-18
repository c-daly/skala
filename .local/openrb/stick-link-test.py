"""One attended, raised-track test of the paired controller's Bluetooth disconnect."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import JointState

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'software/talos'))
from dualshock_input import DualShockInput

ADDRESS = '06:12:9C:84:0F:5F'
BLUEZ = ['/usr/bin/busctl', '--system', '--timeout=2s']
DEVICE = '/org/bluez/hci0/dev_' + ADDRESS.replace(':', '_')
MOTORS = {'right_track_motor': -9, 'left_track_motor': 9}


def connected():
    reply = subprocess.run(BLUEZ + ['get-property', 'org.bluez', DEVICE,
                                    'org.bluez.Device1', 'Connected'],
                           capture_output=True, text=True, timeout=2.5, check=True)
    result = reply.stdout.strip()
    if result not in ('b true', 'b false'):
        raise RuntimeError(f'Unexpected BlueZ reply: {result}')
    return result == 'b true'


class Observer(Node):
    def __init__(self, stream):
        super().__init__('skala_bluetooth_drop_observer')
        self.stream = stream
        self.latest = None
        self.first_moving = None
        self.first_armed = None
        self.create_subscription(DiagnosticArray, '/diagnostics', self.status, 10)
        self.create_subscription(JointState, '/skala/drive/joint_states', self.joints,
                                 qos_profile_sensor_data)

    def record(self, event, **data):
        self.stream.write(json.dumps({'t':time.monotonic(), 'event':event, **data})+'\n')
        self.stream.flush()

    def status(self, message):
        relevant = {s.name: s for s in message.status}
        if not ({'Track drive', *MOTORS} <= relevant.keys()):
            return
        receipt = time.monotonic()
        stamp = message.header.stamp
        publish_delay = time.time() - stamp.sec - stamp.nanosec * 1e-9
        if not -0.1 <= publish_delay < 0.45:
            return
        drive = relevant['Track drive']
        fields = {v.key:v.value for v in drive.values}
        motors = {}
        for name in MOTORS:
            status = relevant[name]
            data = {v.key:v.value for v in status.values}
            if 'sample_age_s' in data:
                motors[name] = {k:int(data[k]) for k in ('position','velocity','goal','torque','watchdog','error')}
                motors[name]['acquired'] = receipt - max(0, publish_delay) - float(data['sample_age_s'])
        self.latest = dict(receipt=receipt, reason=drive.message, fields=fields, motors=motors)
        self.record('diagnostics', **self.latest)
        if self.first_armed is None and fields.get('phase') in ('ready', 'enabling'):
            self.first_armed = receipt
        if self.first_moving is None and any(s['goal'] or s['velocity'] for s in motors.values()):
            self.first_moving = receipt

    def joints(self, msg):
        self.record('joints', names=list(msg.name), position=list(msg.position), velocity=list(msg.velocity))


def stopped(motors):
    return (motors.keys() == MOTORS.keys()
            and all(all(m[k] == 0 for k in ('velocity','torque','goal','watchdog','error'))
                    for m in motors.values()))


def run(observer, args):
    if not connected():
        raise RuntimeError('The bonded controller must be connected for this test.')
    pad = DualShockInput(directions=args.directions)
    process = None
    deadline = time.monotonic() + args.wait_seconds
    last_print = 0
    ready = False
    held_since = moving_since = trigger = None
    open_seen = True
    previous = None
    last_data = {}
    last_trigger_input = None
    previous_frame = None
    down = None
    stop_sample = None
    try:
        pad.open()
        dev = os.fstat(pad._fd).st_rdev
        uniq = Path(f'/sys/dev/char/{os.major(dev)}:{os.minor(dev)}/device/uniq').read_text().strip()
        if uniq.upper() != ADDRESS:
            raise RuntimeError(f'Unexpected controller hardware address {uniq}.')
        while rclpy.ok():
            rclpy.spin_once(observer, timeout_sec=0.015)
            now = time.monotonic()
            if now >= deadline:
                raise RuntimeError('Test deadline expired.')
            if open_seen:
                try:
                    state = pad.poll()
                    data = dict(ready=bool(state.ready), held=bool(state.held), stop=bool(state.stop),
                                forward=state.forward, turn=state.turn)
                except OSError as exc:
                    open_seen = False
                    observer.record('reader_lost', detail=str(exc))
                    data = {}
                if data != previous:
                    observer.record('input', **data)
                    previous = data
                last_data = data
            forward = (last_data.get('ready') and last_data.get('held') and
                       not last_data.get('stop') and last_data.get('forward',0) >= .85)
            held_since = (held_since or now) if forward else None
            frame = observer.latest
            if now - last_print >= 8:
                last_print = now
                print(f'Observer: {"verifying stop" if trigger else "waiting for held forward motion" if ready else "waiting for stationary baseline"}', flush=True)
            if not trigger:
                if not open_seen:
                    raise RuntimeError('Controller disconnected before the planned trigger.')
                if observer.first_moving is not None and now-observer.first_moving > 4.0:
                    raise RuntimeError('Forward motion exceeded four seconds without a qualifying disconnect.')
                if observer.first_armed is not None and now-observer.first_armed > 15:
                    raise RuntimeError('Tracks armed for 15 seconds without qualifying motion.')
            if trigger and now-trigger > 2.7:
                raise RuntimeError('Stop and Bluetooth disconnect were not verified by the deadline.')
            if frame is None or now - frame['receipt'] > 1.1:
                if ready:
                    raise RuntimeError('Lost ROS drive diagnostics.')
                continue
            motors, fields = frame['motors'], frame['fields']
            recent = len(motors) == 2 and all(now-s['acquired'] < 1.05 for s in motors.values())
            if fields.get('directions') != args.directions:
                raise RuntimeError(f"Drive mode is {fields.get('directions')}, expected {args.directions}.")
            if not ready:
                if (fields.get('phase')=='disarmed' and fields.get('centered_and_released')=='True'
                        and fields.get('openrb_connected')=='True' and fields.get('gamepad_open')=='True'
                        and stopped(motors) and recent and last_data.get('ready') and not last_data.get('held')):
                    ready = True
                    observer.record('baseline', motors=motors, input=last_data)
                    print('READY: both motors stopped, controller released, observer monitoring.', flush=True)
                elif observer.first_armed is not None or observer.first_moving is not None:
                    raise RuntimeError('Arming or motion preceded the verified stationary baseline.')
                continue
            if trigger:
                if process.poll() is not None and down is None:
                    output, err = process.communicate()
                    observer.record('disconnect_return', rc=process.returncode, stdout=output, stderr=err)
                    # BlueZ may remove the HID devices before its Disconnect
                    # method returns. Confirm controller state independently.
                    if not connected():
                        down = time.monotonic()
                        observer.record('bluez_disconnected')
                    else:
                        raise RuntimeError('The controller is still connected after the disconnect request.')
                if frame is previous_frame:
                    continue
                previous_frame = frame
                if not recent:
                    continue
                sample = min(m['acquired'] for m in motors.values())
                if sample <= trigger:
                    continue
                if (fields.get('phase')=='disarmed' and fields.get('openrb_connected')=='True'
                        and fields.get('gamepad_open')=='False' and stopped(motors)):
                    if frame['reason'] not in ('gamepad closed','waiting for fresh controller reports'):
                        raise RuntimeError(f"Another disarm cause was observed: {frame['reason']}.")
                    if stop_sample is None:
                        stop_sample = dict(sample=sample, motors=motors, reason=frame['reason'])
                    elif down is not None and sample > stop_sample['sample'] + .20:
                        if all(abs(s['position']-stop_sample['motors'][m]['position']) <= 2 for m,s in motors.items()):
                            return dict(outcome='passed', method='BlueZ Device1.Disconnect', controller=ADDRESS,
                                        trigger=trigger, input_at_trigger=last_trigger_input, bluez_down_confirmed=down,
                                        first_stopped_readback=stop_sample, second_stopped_readback=motors)
                        stop_sample = dict(sample=sample, motors=motors, reason=frame['reason'])
                elif sample > trigger + 1.1 and any(s['torque'] or s['velocity'] or s['goal'] for s in motors.values()):
                    raise RuntimeError('A motor was still active more than one second after the disconnect request.')
                continue
            if frame is previous_frame:
                continue
            previous_frame = frame
            qualifies = (recent and fields.get('phase')=='ready' and fields.get('gamepad_open')=='True'
                         and all(s['torque']==1 and s['watchdog']==10 and s['error']==0
                                 and s['goal']==MOTORS[m] and s['velocity']*MOTORS[m]>0
                                 and now-s['acquired']<.32 for m,s in motors.items()))
            if not qualifies or held_since is None:
                moving_since = None
                continue
            acquired = min(m['acquired'] for m in motors.values())
            if moving_since is None:
                moving_since = acquired
            if acquired-moving_since >= .5 and now-held_since >= .5:
                last_trigger_input = dict(last_data)
                trigger = time.monotonic()
                observer.record('disconnect_requested', input=last_trigger_input, motors=motors)
                print('Both motors moving on held forward input. Disconnecting the bonded controller.', flush=True)
                process = subprocess.Popen(BLUEZ+['call','org.bluez',DEVICE,'org.bluez.Device1','Disconnect'],
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                previous_frame = frame
        raise RuntimeError('ROS shutdown interrupted the test.')
    finally:
        pad.close()
        if process is not None and process.poll() is None:
            process.kill()
            process.communicate(timeout=1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', required=True, help='run the attended disconnect test')
    parser.add_argument('--directions', choices=('stick','dpad'), default='stick')
    parser.add_argument('--evidence-dir', type=Path, required=True)
    parser.add_argument('--wait-seconds', type=int, default=120, choices=range(20,601), metavar='20..600')
    args=parser.parse_args()
    args.evidence_dir.mkdir(parents=True,exist_ok=True)
    result=args.evidence_dir/'result.json'
    if result.exists():
        parser.error('Use a new evidence directory.')
    with (args.evidence_dir/'trace.jsonl').open('x') as stream:
        observer=None
        try:
            rclpy.init(args=[])
            observer=Observer(stream)
            summary=run(observer,args)
        except BaseException as exc:
            summary=dict(outcome='inconclusive',detail=repr(exc))
            print(f'Fallback: stopping drive service. {exc}',flush=True)
            try:
                stop=subprocess.run(['/usr/bin/systemctl','--user','stop','skala-gamepad.service'],
                                    capture_output=True,text=True,timeout=7)
                summary['fallback_service_stop']={'returncode':stop.returncode,'detail':stop.stderr}
            except Exception as stop_err:
                summary['fallback_service_stop']={'error':repr(stop_err)}
        finally:
            if observer:
                observer.destroy_node()
            rclpy.try_shutdown()
        result.write_text(json.dumps(summary,indent=2)+'\n')
        print(summary['outcome'],result,flush=True)
        return int(summary['outcome']!='passed')


if __name__=='__main__':
    sys.exit(main())
