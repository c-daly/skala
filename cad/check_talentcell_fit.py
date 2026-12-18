"""Compare battery positions without changing the assembled model or print exports.

Run .venv/bin/python cad/check_talentcell_fit.py --drive 100 20 20
Use pack length, width and thickness in mm. The default retains the original
standoffs. --widen checks an alternative that would involve deck disassembly.
Clearance volumes only. Physical mounting, wiring and load capacity are open.
"""

import argparse
from math import sqrt

from build123d import Plane

import harness_s1
import sensors_s1 as sensors
import staged_base as base
import upper_s1 as upper
from audit_sensors_s1 import hole_axes, volume


POSTS = [(x, y) for x in (-80, 8) for y in (-56, 56)]
TALENTCELL = (162, 84, 29)  # PB030201-35 body, ports facing aft
DRIVE = (100, 20, 20)  # provisional, excluding the pigtail


def check(condition, message):
    if not condition:
        raise ValueError(message)


def obstacles(model):
    frame = sensors.bridge_side()
    fixed = {"left frame": frame, "right frame": frame.mirror(Plane.XZ),
             "pan base": sensors.pan_base(), "pan servo": sensors.pan_servo(),
             **harness_s1.parts()}
    for side in (-1, 1):
        for mx in base.G["fixed_mount_x"]:
            foot = base.bracket().translate((mx + base.G["module_robot_x"], 0, 0))
            fixed[f"foot {side} {mx}"] = foot if side == 1 else foot.mirror(Plane.XZ)
            for name, item in base.fixed_hardware(side, mx).items():
                fixed[f"{side} {mx} {name}"] = item
    for x, y in upper.PI_BASE + upper.OPENCR_BASE + sensors.BRIDGE_FEET:
        fixed[f"underside screw {x} {y}"] = upper.cylinder(3.5, 3.5, (x, y, 56.5))
    for name, item in model.items():
        if name.startswith(("pi_column_", "opencr_column_")):
            fixed[name] = item
    return fixed


def original(model, fixed, bank_size, drive_size):
    fixed.update(model)
    fixed["lidar shelf"] = sensors.lidar_bridge()
    fixed["interface carrier"] = sensors.interface_carrier()
    fixed.update(sensors.moving_parts())  # camera facing forward for insertion
    module = base.module_parts(include_links=False)
    for side in (-1, 1):
        for name, item in module.items():
            fixed[f"track {side} {name}"] = base.to_robot(item, side)

    def clear(label, item):
        for name, obstacle in fixed.items():
            check(volume(item, obstacle) < 1e-5, f"{label} intersects {name}")

    length, width, thickness = bank_size
    dl, dw, dh = drive_size
    # The drive pack sits above the feet, at X=-32..68 for a 100 mm pack.
    # Check a straight insertion from the front, including 2 mm around it.
    # The rear bank stands on its long edge. Check its full sweep from aft.
    rear = -116 - thickness
    bank = base.box((thickness, length, width), (rear + thickness / 2, 0, 60 + width / 2))
    clear("rear insertion", base.box((thickness + 65, length, width),
                                     (rear + (thickness - 65) / 2, 0, 60 + width / 2)))
    check(60 + width < 178, "Rear pack reaches the LiDAR rotor height")
    check(length / 2 + 35 < 122, "Plug allowance reaches the tread lane")
    holes = hole_axes(model["deck"], 1.7)
    for sign in (-1, 1):
        drive = base.box(drive_size, (18, sign * 55, 15 + dh / 2))
        start = 18 - dl / 2 - 2
        check(18 + dl / 2 + 2 <= 100, "Drive pack extends past chassis front")
        clear(f"drive insertion on side {sign}",
              base.box((165 - start, dw + 4, dh + 4),
                       ((165 + start) / 2, sign * 55, 15 + dh / 2)))
        check(volume(bank, drive) == 0, "Battery overlap")
        clear(f"USB plug on side {sign}", base.box((thickness, 35, width),
              (rear + thickness / 2, sign * (length / 2 + 17.5), 60 + width / 2)))
        # Candidate P6 rear-row hold points. Probe insertion from the rear
        # above the plate and a straight 7 mm tool envelope from below.
        y = sign * 40
        check((-104, y) in holes, f"No P6 hole at (-104, {y})")
        clear("upper mounting access", base.box((65, 8, 6), (-130.5, y, 67)))
        clear("lower mounting access", upper.cylinder(3.5, 85, (-104, y, -25)))
    check(rear >= -152, "Bank body projects past the rear track carriers")
    print("Original four standoffs retained. Drive insertion clear on either side with head forward.")
    print(f"Drive body {dl:g} × {dw:g} × {dh:g} at 15 mm above P5, 5.5 mm over foot screws")
    print(f"Upright bank at rear, {bank.distance_to(model['deck']):.1f} mm from deck, "
          f"{rear + 152:g} mm inside rear carrier ends")
    print("Clear rear approach, 35 mm straight plug allowance, and P6 access at (-104, ±40)")


def widened(model, fixed, bank_size, drive_size):
    chassis, deck = model["chassis"], model["deck"]
    for name, plate, surfaces in [("P5", chassis, (-6, -0.2)), ("P6", deck, (60, 63.8))]:
        holes = hole_axes(plate, 1.7)
        for x, y in POSTS:
            check((x, y) in holes, f"{name} missing hole at {(x, y)}")
            for z in surfaces:
                # Probe the full washer footprint, also covering the smaller post end.
                land = upper.ring(7, 3.4, 0.2, (x, y, z))
                check(abs(volume(plate, land) - land.volume) < 1e-5,
                      f"{name} incomplete bearing surface at {(x, y, z)}")
        print(f"{name}  Four existing holes and full 7 mm lands on both faces")

    # The straight two-hole move is a useful negative control.
    frame = fixed["left frame"]
    check(volume(frame, upper.cylinder(2.84, 3, (24, 48, 64.5))) > 0.1,
          "Recheck P11 geometry and original front row")
    print("Control  Front screw at (24, 48) collides with the LiDAR foot")
    posts = {}
    for x, y in POSTS:
        # Circular envelope of a 5 mm across-flats hex in any orientation.
        posts[f"column {x} {y}"] = upper.cylinder(5 / sqrt(3), 60, (x, y, 0))
        for label, z in [("upper", 64), ("lower", -9.5)]:
            posts[f"{label} screw {x} {y}"] = upper.cylinder(3.5, 3.5, (x, y, z))
    for label, item in posts.items():
        for name, obstacle in fixed.items():
            check(volume(item, obstacle) < 1e-5, f"{label} intersects {name}")
    gap = posts["upper screw 8 56"].distance_to(frame)
    print(f"Posts  {112 - 10 / sqrt(3):.2f} mm clear width, {gap:.2f} mm at front washer to P11")

    # Rear face 2 mm inside the chassis. Leave the full end face open aft
    # for a 35 mm straight plug. This does not model a cable's bend radius.
    length, width, height = bank_size
    drive_length, drive_width, drive_height = drive_size
    bank = base.box(bank_size, (-98 + length / 2, 0, 2 + height / 2))
    plug = base.box((35, width, height), (-98 - 35 / 2, 0, 2 + height / 2))
    drive = base.box(drive_size, (0, 0, 57 - drive_height / 2))
    check(length <= 198 and width <= 152, "Bank overhangs P5")
    check(drive_length <= 108 and drive_width <= 120, "Drive pack projects past P6")
    for label, item in [("bank", bank), ("drive pack", drive), ("USB plug space", plug)]:
        for name, obstacle in {**fixed, **posts, "deck": deck, "chassis": chassis}.items():
            check(volume(item, obstacle) < 1e-5, f"{label} intersects {name}")
    separation = 57 - drive_height - 2 - height
    check(separation > 0, "Insufficient height between the two battery bodies")
    check(volume(plug, drive) < 1e-5, "Drive pack enters the plug space")
    print(f"Battery bodies  {separation:g} mm apart, {bank.distance_to(fixed['pan base']):.2f} mm to camera base")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--widen", action="store_true", help="check alternate post locations")
    for option, default in [("--bank", TALENTCELL), ("--drive", DRIVE)]:
        parser.add_argument(option, type=float, nargs=3, default=default, metavar=("L", "W", "H"))
    args = parser.parse_args()
    check(all(0 < v < 300 for v in (*args.bank, *args.drive)), "Check dimensions in mm")
    model = upper.installed()
    (widened if args.widen else original)(model, obstacles(model), args.bank, args.drive)
    print("Nominal CAD only. Check current electronics, cable bends, restraints and load capacity.")
