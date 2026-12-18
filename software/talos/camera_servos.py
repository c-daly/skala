"""Commission one camera servo at a time on the Pi's PCA9685 breakout."""

import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path


BUS = 1
ADDRESS = 0x40
MODE1, MODE2 = 0x00, 0x01
LED0 = 0x06
PRE_SCALE = 0xFE
SLEEP, EXTCLK, RESTART = 0x10, 0x40, 0x80
FULL_OFF = 0x10
AXES = {"pan": 0, "tilt": 1}
OSCILLATOR_HZ = 25_000_000  # PCA9685 nominal internal oscillator
PRESCALE_50HZ = round(OSCILLATOR_HZ / (4096 * 50)) - 1
NEUTRAL_TICKS = round(0.0015 * OSCILLATOR_HZ / (PRESCALE_50HZ + 1))
OBSERVATION_TICKS = round(0.00165 * OSCILLATOR_HZ / (PRESCALE_50HZ + 1))
NUDGE_TICKS = 6  # Nominal 29.3 us at this prescale. No angle is inferred.
TRIM_LIMIT = 30
TRIM_STEP = 4
# Decreasing tilt lowers the lens on this head. Approach level in single
# ticks only. This software bound does not establish mechanical clearance.
TRIM_MIN = {"pan": -TRIM_LIMIT, "tilt": -96}  # 211 counts, nominally 1.030 ms
TRIM_PATH = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "skala/camera-servos.json"


def valid_offset(axis, value):
    return axis in AXES and type(value) is int and TRIM_MIN[axis] <= value <= TRIM_LIMIT


def valid_step(axis, previous, target):
    if not (valid_offset(axis, previous) and valid_offset(axis, target)):
        return False
    limit = 1 if min(previous, target) < -TRIM_LIMIT else TRIM_STEP
    return abs(target - previous) <= limit


def validate_trims(offsets):
    if (not isinstance(offsets, dict) or offsets.keys() != AXES.keys()
            or any(not valid_offset(axis, t) for axis, t in offsets.items())):
        raise ValueError("Expected bounded integer offsets for pan and tilt")
    return dict(offsets)


def load_trims(path=TRIM_PATH):
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        return {name: 0 for name in AXES}
    if (not isinstance(data, dict) or data.get("version") != 1 or data.get("channels") != AXES
            or data.get("prescale") != PRESCALE_50HZ or data.get("neutral_ticks") != NEUTRAL_TICKS):
        raise ValueError(f"Invalid camera servo configuration in {path}")
    return validate_trims(data.get("offset_ticks"))


def save_trims(offsets, path=TRIM_PATH):
    data = dict(version=1, channels=AXES, prescale=PRESCALE_50HZ,
                neutral_ticks=NEUTRAL_TICKS, offset_ticks=validate_trims(offsets))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        try:
            json.dump(data, tmp, indent=2)
            tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


class Registers:
    """i2ctransfer uses one I2C_RDWR ioctl for each group of messages."""

    def transfer(self, messages):
        result = subprocess.run(
            ["i2ctransfer", "-y", str(BUS), *messages], capture_output=True,
            text=True, timeout=2, check=False,
        )
        if result.returncode:
            raise OSError(result.stderr.strip() or "I2C transfer failed")
        return [int(word, 16) for word in result.stdout.split()]

    def read(self, *registers):
        # Each register gets an explicit pointer, independent of MODE1.AI.
        messages = []
        for register in registers:
            messages.extend([f"w1@{ADDRESS:#x}", str(register), "r1"])
        values = self.transfer(messages)
        if len(values) != len(registers):
            raise OSError("Incomplete PCA9685 register read")
        return values

    def write(self, start, *values):
        # One final STOP commits all four PWM bytes together in normal MODE2.
        messages = []
        for register, value in enumerate(values, start):
            messages.extend([f"w2@{ADDRESS:#x}", str(register), str(value)])
        self.transfer(messages)


def full_off_outputs(regs):
    off_high = regs.read(*(LED0 + channel * 4 + 3 for channel in range(16)))
    return [bool(value & FULL_OFF) for value in off_high]


def set_output(regs, channel, ticks):
    start = LED0 + channel * 4
    values = [0, 0, ticks & 0xFF, ticks >> 8] if ticks else [0, 0, 0, FULL_OFF]
    regs.write(start, *values)
    if regs.read(*range(start, start + 4)) != values:
        raise RuntimeError(f"Channel {channel} PWM register readback failed")


def prepare(regs):
    mode, mode2, prescale = regs.read(MODE1, MODE2, PRE_SCALE)
    if mode & EXTCLK or mode2 & 0x10 or not mode2 & 0x04:
        raise RuntimeError("Centering requires internal clock, non-inverted push-pull outputs")
    # Frequency and oscillator changes apply to every output on this chip.
    if not all(full_off_outputs(regs)):
        raise RuntimeError("Centering requires all 16 channels to have their full-off bit set")
    running = mode & ~(RESTART | SLEEP)
    if prescale != PRESCALE_50HZ:
        regs.write(MODE1, running | SLEEP)
        regs.write(PRE_SCALE, PRESCALE_50HZ)
    if prescale != PRESCALE_50HZ or mode & SLEEP:
        regs.write(MODE1, running)
        time.sleep(0.001)  # NXP specifies up to 500 us for oscillator startup.
    actual_mode, actual_prescale = regs.read(MODE1, PRE_SCALE)
    if actual_mode & (SLEEP | EXTCLK) or actual_prescale != PRESCALE_50HZ:
        raise RuntimeError("PCA9685 internal oscillator / 50 Hz prescaler readback failed")


def trim(regs, channel, previous, target):
    """Apply one bounded alignment step and stop pulses at the new position."""
    axis = next((name for name, number in AXES.items() if channel == number), None)
    if not valid_step(axis, previous, target):
        raise ValueError("Invalid camera alignment step")
    prepare(regs)
    try:
        direction = 1 if target >= previous else -1
        for offset in range(previous, target + direction, direction):
            set_output(regs, channel, NEUTRAL_TICKS + offset)
            if offset != target:
                time.sleep(.04)
        time.sleep(.65)
    finally:
        set_output(regs, channel, 0)
    if not all(full_off_outputs(regs)):
        raise RuntimeError("An output is still enabled")


def center(regs, channel, *, show_motion=False, nudge=0):
    if channel not in AXES.values() or nudge not in (-1, 0, 1) or (show_motion and nudge):
        raise ValueError("Expected one camera channel and one test")
    prepare(regs)
    try:
        if nudge:
            set_output(regs, channel, NEUTRAL_TICKS)
            print(f"Channel {channel}: starting at neutral", flush=True)
            time.sleep(1)
            for step in range(1, NUDGE_TICKS + 1):
                set_output(regs, channel, NEUTRAL_TICKS + nudge * step)
                time.sleep(0.05)
            print(f"Channel {channel}: holding {nudge * NUDGE_TICKS:+d} ticks", flush=True)
            time.sleep(1)
            for step in range(NUDGE_TICKS - 1, 0, -1):
                set_output(regs, channel, NEUTRAL_TICKS + nudge * step)
                time.sleep(0.05)
        if show_motion:
            print("Watch the free shaft: motion starts in five seconds", flush=True)
            time.sleep(5)
            set_output(regs, channel, OBSERVATION_TICKS)
            print(f"Channel {channel}: small offset for three seconds", flush=True)
            time.sleep(3)
        set_output(regs, channel, NEUTRAL_TICKS)
        print(f"Channel {channel}: nominal 1500 us at 50 Hz for two seconds", flush=True)
        time.sleep(2)
    finally:
        set_output(regs, channel, 0)
        print(f"Channel {channel}: full-off register confirmed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status", help="read clock settings and per-channel full-off flags")
    for name, help_text in (("center", "command the nominal center for two seconds"),
                            ("observe", "move one free servo a small offset, then return to center"),
                            ("off", "disable pulses on one servo output")):
        sub.add_parser(name, help=help_text).add_argument("axis", choices=AXES)
    nudge = sub.add_parser("nudge", help="after verifying center, step one axis slightly and return")
    nudge.add_argument("axis", choices=AXES)
    nudge.add_argument("direction", choices=("plus", "minus"),
                       help="pulse width change, physical direction depends on mounting")
    step = sub.add_parser("trim", help="apply one small adjustment in ticks from neutral")
    step.add_argument("axis", choices=AXES)
    step.add_argument("previous", type=int)
    step.add_argument("target", type=int)
    sub.add_parser("recall", help="apply the saved trim on one axis").add_argument("axis", choices=AXES)
    args = parser.parse_args()
    regs = Registers()
    if args.action == "status":
        mode, mode2, prescale = regs.read(MODE1, MODE2, PRE_SCALE)
        active = [i for i, disabled in enumerate(full_off_outputs(regs)) if not disabled]
        print(f"I2C {BUS}, address {ADDRESS:#x}; MODE1={mode:#04x}, MODE2={mode2:#04x}, "
              f"prescale={prescale}; channels without full-off flag: {active}")
        return

    lock_dir = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    with (lock_dir / "skala-camera-servos.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        channel = AXES[args.axis]
        if args.action == "off":
            set_output(regs, channel, 0)
            print(f"Channel {channel}: full-off register confirmed")
        elif args.action == "trim":
            trim(regs, channel, args.previous, args.target)
        elif args.action == "recall":
            if not TRIM_PATH.is_file():
                raise ValueError("No saved camera alignment")
            saved = load_trims()[args.axis]
            trim(regs, channel, saved, saved)
        elif args.action == "nudge":
            center(regs, channel, nudge=1 if args.direction == "plus" else -1)
        else:
            center(regs, channel, show_motion=args.action == "observe")


def interrupt(signum, frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
        sys.exit(f"Camera servo: {error}")
