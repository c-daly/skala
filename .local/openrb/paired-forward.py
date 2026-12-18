"""One attended eight-second forward test with the chassis raised."""
import fcntl
import json
import tempfile
import termios
import time
from pathlib import Path

from dynamixel_sdk import COMM_SUCCESS, GroupSyncWrite, PacketHandler, PortHandler
from dynamixel_inventory import read_motor

device = '/dev/serial/by-id/usb-ROBOTIS_OpenRB-150_1F05925750323952582E3120FF052A40-if00'
port = PortHandler(device)
bus = PacketHandler(2.0)
run = Path(tempfile.mkdtemp(prefix='paired-forward-', dir=Path(__file__).parent))
record = {'before': {}, 'after': {}, 'timeout_ms': 200, 'device': device}

goals = {1: -9, 2: 9}
zeros = dict.fromkeys(goals, 0)
print('Evidence:', run, flush=True)

def check(result, error, action):
    if result != COMM_SUCCESS or error:
        raise RuntimeError(f'{action}: {bus.getTxRxResult(result)}, device error {error}')

def read(motor, address, width):
    value, result, error = getattr(bus, f'read{width}ByteTxRx')(port, motor, address)
    check(result, error, f'read {motor}/{address}')
    return value

def set_checked(motor, address, width, value):
    result, error = getattr(bus, f'write{width}ByteTxRx')(port, motor, address, value)
    check(result, error, f'write {motor}/{address}')
    if read(motor, address, width) != value:
        raise RuntimeError(f'ID {motor}: register {address} did not read back {value}')

def unpack_feedback(data):
    if len(data) != 18:
        raise RuntimeError(f'Incomplete feedback block: {len(data)} bytes')
    return (
        int.from_bytes(data[0:4], 'little', signed=True),
        int.from_bytes(data[4:8], 'little', signed=True),
        int.from_bytes(data[16:18], 'little') / 10,
    )

def feedback(motor):
    data, result, error = bus.readTxRx(port, motor, 128, 18)
    check(result, error, f'read feedback on ID {motor}')
    return unpack_feedback(data)

def snapshot(motor):
    state = read_motor(port, bus, motor)
    for key, addr, size in [('secondary',12,1), ('goal',104,4), ('profile_accel',108,4),
                            ('profile_velocity',112,4), ('velocity',128,4)]:
        state[key] = read(motor, addr, size)
    return state

def write_pair(address, width, values):
    packet = GroupSyncWrite(port, bus, address, width)
    for motor, value in values.items():
        if not packet.addParam(motor, list(value.to_bytes(width, 'little', signed=True))):
            raise RuntimeError(f'Cannot build paired command for ID {motor}')
    check(packet.txPacket(), 0, f'paired write register {address}')

def disarm():
    errors = []
    try:
        port.is_using = False
        write_pair(64, 1, zeros)
    except Exception as exc:
        record['paired_disable_error'] = str(exc)
    for motor in goals:
        try:
            port.is_using = False
            set_checked(motor, 64, 1, 0)
        except Exception as exc:
            errors.append(str(exc))
    if errors:
        raise RuntimeError(f'Torque-off unconfirmed: {errors}')
    record['both_torque_off_verified'] = True
    for motor in goals:
        set_checked(motor, 98, 1, 0)
        set_checked(motor, 104, 4, 0)

try:
    if not port.setBaudRate(57600):
        raise RuntimeError('OpenRB port unavailable')
    port.ser.exclusive = True
    fcntl.ioctl(port.ser.fileno(), termios.TIOCEXCL)
    for motor in (1,2):
        s = snapshot(motor)
        record['before'][motor] = s
        if not (s['id'] == motor and s['model_number'] == 1060 and s['firmware_version'] >= 45
                and s['operating_mode'] == 1 and s['drive_mode'] == 0 and s['secondary'] == 255
                and s['startup_configuration'] == 0 and s['torque_enable'] == 0 and s['velocity'] == 0
                and s['bus_watchdog_20ms'] == 0 and 90 <= s['present_voltage_decivolts'] <= 120
                and s['present_temperature_c'] < 50 and not s['hardware_error_status'] and not s['status_alert']):
            raise RuntimeError(f'Preflight mismatch on ID {motor}')
    record['idle_volts'] = []
    for cycle in range(11):
        voltages = []
        for motor in (1, 2):
            velocity, position, volts = feedback(motor)
            if velocity != 0 or not 9.0 <= volts <= 12.0:
                raise RuntimeError(f'Unstable preflight on ID {motor}: {velocity=}, {volts=}')
            voltages.append(volts)
        record['idle_volts'].append(voltages)
        if cycle < 10:
            time.sleep(0.5)
    print('Five-second stationary check passed.', flush=True)
    for motor in (1,2):
        set_checked(motor,104,4,0)
        if read(motor,64,1) != 0:
            raise RuntimeError('Unexpected torque during zero-goal setup')

    try:
        for motor in goals:
            set_checked(motor, 98, 1, 10)
        for motor in goals:
            set_checked(motor, 64, 1, 1)
        for motor in goals:
            if read(motor, 98, 1) != 10 or read(motor, 104, 4) or read(motor, 128, 4):
                raise RuntimeError(f'Watchdog or stopped state mismatch on ID {motor}')
        record['start_counts'] = {motor: feedback(motor)[1] for motor in goals}
        record['goals'] = goals
        record['samples'] = []
        print('Forward starts now. Right -2.06 RPM, left +2.06 RPM.', flush=True)
        start = time.monotonic()
        deadline = start + 8.0
        last = {motor: start for motor in goals}
        next_report = start + 2
        write_pair(104, 4, goals)
        for motor, goal in goals.items():
            if read(motor, 104, 4) != goal % (1 << 32):
                raise RuntimeError(f'Goal readback mismatch on ID {motor}')
        while time.monotonic() < deadline:
            cycle = {}
            for motor, goal in goals.items():
                if time.monotonic() >= deadline:
                    break
                if time.monotonic() - last[motor] > 0.15:
                    raise RuntimeError(f'Feedback gap on ID {motor}')
                speed, position, volts = feedback(motor)
                now = time.monotonic()
                if now - last[motor] > 0.15:
                    raise RuntimeError(f'Delayed response from ID {motor}')
                last[motor] = now
                record['samples'].append([round(now-start,3), motor, speed, position, volts])
                if not 9.0 <= volts <= 12.0 or abs(speed) > 25 or speed * goal < -18:
                    raise RuntimeError(f'Unexpected feedback from ID {motor}: {speed=}, {volts=}')
                cycle[motor] = (position, volts)
            now = time.monotonic()
            if now >= next_report and len(cycle) == 2:
                print(f'{now-start:.1f} s, right/left (counts, volts): {cycle[1]}, {cycle[2]}', flush=True)
                next_report += 2
            time.sleep(max(0, min(0.04, deadline - time.monotonic())))
        record['zero_command_s'] = time.monotonic() - start
        write_pair(104, 4, zeros)
    finally:
        disarm()
    time.sleep(0.35)
    for motor, goal in goals.items():
        state = snapshot(motor)
        record['after'][motor] = state
        if any(state[key] for key in ('torque_enable','goal','velocity','bus_watchdog_20ms','hardware_error_status','status_alert')):
            raise RuntimeError(f'Final stop check failed on ID {motor}')
        positions = [row[3] for row in record['samples'] if row[1] == motor]
        displacement = positions[-1] - record['start_counts'][motor]
        print(f'ID {motor}: {displacement:+d} counts before stop, torque off, zero speed, zero hardware errors.', flush=True)
        if goal * displacement <= 0:
            raise RuntimeError(f'Encoder movement inconsistent with forward on ID {motor}')
    record['passed'] = True
except BaseException as exc:
    record['failure'] = repr(exc)
    raise
finally:
    try:
        if port.is_open:
            port.closePort()
    finally:
        (run/'result.json').write_text(json.dumps(record, indent=2) + '\n')
