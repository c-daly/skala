"""Run one attended right-track jog toward the nose, with both tracks raised."""
import fcntl
import json
import sys
import tempfile
import termios
import time
from pathlib import Path

from dynamixel_sdk import COMM_SUCCESS, PacketHandler, PortHandler
from dynamixel_inventory import read_motor

device = '/dev/serial/by-id/usb-ROBOTIS_OpenRB-150_1F05925750323952582E3120FF052A40-if00'
port = PortHandler(device)
bus = PacketHandler(2.0)
run = Path(tempfile.mkdtemp(prefix='right-jog-8s-', dir=Path(__file__).parent))
record = {'before': {}, 'after': {}, 'timeout_ms': 200, 'device': device}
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

def snapshot(motor):
    state = read_motor(port, bus, motor)
    for key, addr, size in [('secondary',12,1), ('goal',104,4), ('profile_accel',108,4),
                            ('profile_velocity',112,4), ('velocity',128,4)]:
        state[key] = read(motor, addr, size)
    return state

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
    for motor in (1,2):
        set_checked(motor,104,4,0)
        if read(motor,64,1) != 0:
            raise RuntimeError('Unexpected torque during zero-goal setup')
    try:
        set_checked(1,98,1,10)
        set_checked(1,64,1,1)
        if read(1,104,4) != 0 or read(1,128,4) != 0:
            raise RuntimeError('Failed to verify zero speed')
        if read(2,64,1) != 0:
            raise RuntimeError('Left motor torque must be off')
        record['motion_start_counts'] = read(1,132,4)
        record['goal_raw_signed'] = -9
        record['samples'] = []
        print('Running eight seconds at -2.06 RPM on ID 1.', flush=True)
        start = time.monotonic()
        deadline = start + 8.0
        set_checked(1,104,4,(-9) & 0xffffffff)
        last_packet = start
        while True:
            now = time.monotonic()
            if now >= deadline:
                break
            if now-last_packet > 0.15:
                raise RuntimeError('Delayed feedback while jogging')
            if now-start >= 0.04:
                velocity = read(1,128,4)
                signed_velocity = velocity if velocity < 2**31 else velocity - 2**32
                record['samples'].append([round(now-start,3), signed_velocity, read(1,132,4)])
                last_packet = now
            time.sleep(max(0, min(0.05, deadline-time.monotonic())))
        record['zero_command_s'] = time.monotonic() - start
        set_checked(1,104,4,0)
    finally:
        set_checked(1,64,1,0)
        set_checked(1,98,1,0)
        set_checked(1,104,4,0)
        for key, address in [('profile_accel',108),('profile_velocity',112)]:
            previous=record['before'][1][key]
            if read(1,address,4) != previous:
                set_checked(1,address,4,previous)
    time.sleep(0.35)
    for motor in (1,2):
        s=snapshot(motor)
        record['after'][motor]=s
        print('ID',motor,'final torque/goal/velocity/watchdog/hardware-error:',
              s['torque_enable'],s['goal'],s['velocity'],s['bus_watchdog_20ms'],s['hardware_error_status'],
              'position before/after:',record['before'][motor]['present_position_counts'],s['present_position_counts'])
        if any(s[k] for k in ('torque_enable','goal','velocity','bus_watchdog_20ms','hardware_error_status','status_alert')):
            raise RuntimeError(f'Final state check failed for ID {motor}')
    record['passed']=True
except BaseException as exc:
    record['failure']=str(exc)
    raise
finally:
    if port.is_open:
        port.closePort()
    (run/'result.json').write_text(json.dumps(record,indent=2)+'\n')
