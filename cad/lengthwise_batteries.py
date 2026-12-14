"""Lengthwise two-battery fit set for the retained Skala chassis and P6.

From the repository root: .venv/bin/python cad/lengthwise_batteries.py
Robot X forward, Y left, chassis top Z=0. All dimensions in mm. The checks
establish nominal clearances only. Check actual hardware before loaded use.
"""

from functools import cache
from itertools import combinations
from pathlib import Path
from build123d import (
    Align,
    Axis,
    Box,
    Color,
    Compound,
    Cone,
    Cylinder,
    Plane,
    Polygon,
    export_step,
    export_stl,
    extrude,
    fillet,
    import_step,
)

from export_s0_fit import validate_stl
import staged_base as base
import pca9685_chassis_mount as pca
import camera_pan_base_rear_exit as pan

OUT = Path(__file__).resolve().parent / "review" / "lengthwise-batteries"
MAIN_UNDERSIDE = 75
SHELF = 40
# X, Y, bottom, length, width, height. Include 1 mm for a thin pad under each pack.
TALENTCELL = (-60, 0, 5, 162, 84, 28.7)
DRIVE_PACK = (-20, 0, SHELF + 4, 105, 32.2, 23.5)
LOWER_STRAPS = (-117, -7)
UPPER_STRAPS = (-51, 11)
LOWER_FIXINGS = [(x, y) for x, dy in ((-88, 32), (-64, 32), (8, 24)) for y in (-dy, 0, dy)]
SHELF_X = (-64, 32)
FEET_X = (-88, -80, 40, 56)
TOP_X = (-72, -48, -16, 8, 24)
SIDES = (-1, 1)


def block(size, center, radius=0):
    box = Box(*size)
    if radius:
        box = fillet(box.edges().filter_by(Axis.Z), radius)
    return box.translate(center)


def bore(radius, height, center):
    return Cylinder(radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate(center)


def overlap(a, b):
    intersection = a & b
    return 0 if intersection is None else intersection.volume


def battery_envelope(spec):
    x, y, z, length, width, height = spec
    return block((length, width, height), (x, y, z + height / 2))


def slot(x, y, z):
    # 11 mm of straight opening, plus rounded ends for the webbing.
    return block((13, 4, 8), (x, y, z), 1)


def lower_sled():
    # Long axis points aft. Plug and strain relief can leave over the low rear lip.
    sled = block((172, 87, 4), (-60, 0, 2), 3)
    for x in LOWER_STRAPS:
        for side in SIDES:
            sled += block((21, 12, 4), (x, side * 44, 2), 2)
            sled -= slot(x, side * 46, 2)
    for side in SIDES:
        y = side * 45
        for x, length in ((-136, 15), (14, 21)):
            sled += block((length, 7, 4), (x, y - side * 2, 2), 1)
            sled += block((length, 3, 6), (x, y, 7), 1)
        sled += block((3, 12, 3), (-144.5, side * 34, 5.5), 1)
    sled += block((3, 76, 6), (24.5, 0, 7), 1)
    for x, y in LOWER_FIXINGS:
        sled -= bore(1.7, 6, (x, y, -1))
        sled -= Cone(1.7, 3.4, 1.7, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate(
            (x, y, 2.3)
        )
    return sled


def drive_tray():
    # Ears carry the fasteners outside the strap paths and battery compartment.
    z = SHELF + 1.5
    tray = block((120, 64, 3), (-20, 0, z), 3)
    for side in SIDES:
        for x in SHELF_X:
            tray += block((14, 27, 3), (x, side * 40.5, z), 2)
            tray -= bore(1.7, 6, (x, side * 48, SHELF - 1))
        for x in UPPER_STRAPS:
            tray -= slot(x, side * 26, z)
        # Leave a gap in each rail at the two strap passes.
        for x, length in ((-69, 16), (-20, 44), (29, 16)):
            tray += block((length, 3, 6), (x, side * 21.5, SHELF + 6), 1)
        tray += block((3, 11, 3), (-77.5, side * 17.5, SHELF + 4.5), 1)
    tray += block((3, 44, 6), (37.5, 0, SHELF + 6), 1)
    return tray


def tray_post_40mm():
    # Square in plan. Allow 0.5 mm to the track bracket.
    post = block((7, 7, SHELF), (0, 0, SHELF / 2), 1)
    return post - bore(1.7, SHELF + 2, (0, 0, -1))


def main_side_support(side):
    # Outer face at |Y|=51.5 prints flat. The feet land on the uninterrupted grid.
    frame = block((156, 15.5, 10), (-24, 43.75, 70))
    for x in (-96, 48):
        frame += block((8, 7.5, 65), (x, 47.75, 32.5))
    frame += block((24, 7.5, 4), (-88, 47.75, 2))
    frame += block((23, 7.5, 4), (48, 47.75, 2))
    # Knee braces connect the posts to the long beam without blocking the shelf.
    for x, sign in ((-92, 1), (44, -1)):
        triangle = Plane.XZ * Polygon((x, 51), (x, 65), (x + sign * 14, 65), align=None)
        frame += extrude(triangle, amount=7.5, dir=(0, 1, 0)).translate((0, 44, 0))
    for x in FEET_X:
        frame -= bore(1.7, 7, (x, 48, -1))
    for x in TOP_X:
        frame -= bore(1.7, 13, (x, 40, 64))
    # The two Pi adapter underside screws on this side need recessed head space.
    for x in (-8, 16):
        frame -= block((9, 10, 6), (x, 48.5, 73.5))
    tie = Cylinder(1.6, 12).rotate(Axis.X, 90).translate((-96, 47.75, 46))
    frame -= tie
    return frame if side == 1 else frame.mirror(Plane.XZ)


def parts():
    return {
        "deck_frame_left": main_side_support(1),
        "deck_frame_right": main_side_support(-1),
        "drive_tray": drive_tray(),
        "tray_post_40mm": tray_post_40mm(),
        "talentcell_sled": lower_sled(),
    }


def installed(items):
    """Solids in the actual assembly, including the four translated spacers."""
    assembly = {k: v for k, v in items.items() if k != "tray_post_40mm"}
    for x in SHELF_X:
        for side in SIDES:
            assembly[f"post {x} {side}"] = items["tray_post_40mm"].translate((x, 48 * side, 0))
    return assembly


def check(items):
    @cache
    def bounds(shape):
        return shape.bounding_box()

    def clear(name, shape, obstacles):
        for label, other in obstacles.items():
            if bounds(shape).disjoint(bounds(other)):
                continue
            if overlap(shape, other) >= 0.001:
                raise ValueError(f"{name} intersects {label}")

    for name, part in items.items():
        if not part.is_valid or len(part.solids()) != 1:
            raise ValueError(f"Invalid print solid: {name}")
    parts_at_rest = installed(items)
    chassis = base.body_parts()["existing_chassis"]
    deck = base.body_parts()["existing_deck"].translate((0, 0, MAIN_UNDERSIDE - 60))
    surroundings = {
        "P6": deck,
        "pan base": pan.base(),
        "PCA9685 plate": pca.plate().translate((pca.CHASSIS_X, 0, 4)),
    }
    for side in SIDES:
        surroundings[f"controller foot {side}"] = pca.spacer().translate((48, 32 * side, 0))
        surroundings[f"track carrier {side}"] = base.to_robot(base.carrier(), side)
        for x in (-16, 32):
            bracket = base.bracket().translate((x, 0, 0))
            surroundings[f"bracket {x} {side}"] = bracket if side > 0 else bracket.mirror(Plane.XZ)
        # Preserve access for the retained Pi, OpenRB, IMU and LiDAR fasteners under P6.
        for x, y in [
            (-8, 48),
            (16, 48),
            (-104, 32),
            (-24 if side > 0 else -64, 32),
            (-32, 56),
            (40, 56),
        ]:
            surroundings[f"P6 head {x} {y} {side}"] = bore(
                3.5, 3.5, (x, side * y, MAIN_UNDERSIDE - 3.5)
            )
    for (key, a), (label, b) in combinations(parts_at_rest.items(), 2):
        clear(key, a, {label: b})
    for key, part in parts_at_rest.items():
        clear(key, part, surroundings)
    parts_at_rest.update(surroundings)
    lower = battery_envelope(TALENTCELL)
    # Include +2 mm on each drive-pack dimension. Keep the release sweep above the low stops.
    big = battery_envelope((-20, 0, SHELF + 4, 107, 34.2, 25.5))
    clear("TalentCell", lower, parts_at_rest)
    clear("drive pack (+2 mm)", big, parts_at_rest)
    # A rearward straight pull after a 3.5 mm lift, with straps and leads removed.
    withdrawals = {}
    for label, pack, other, stop in (("5 V", lower, big, 7), ("drive", big, lower, SHELF + 6)):
        bb = pack.bounding_box()
        obstacles = {**parts_at_rest, "opposite pack": other}
        lift = block(
            (bb.size.X, bb.size.Y, bb.size.Z + 3.5), (bb.center().X, 0, bb.center().Z + 1.75)
        )
        sweep = block(
            (bb.max.X + 180, bb.size.Y, bb.size.Z), ((bb.max.X - 180) / 2, 0, bb.center().Z + 3.5)
        )
        if sweep.bounding_box().min.Z <= stop:
            raise ValueError("Rear stop blocks extraction")
        withdrawals[label] = sweep
        clear(label + " lift", lift, obstacles)
        clear(label + " withdrawal", sweep, obstacles)
    # Model straight rear clearances, not the as-built connectors or a forced cable bend.
    clear("USB-C exit", block((45, 84, 18), (-163.5, 0, 19)), parts_at_rest)
    clear("drive lead exit", block((100, 20, 14), (-123.5, 0, 56)), parts_at_rest)
    obstacles = {**parts_at_rest, "TalentCell": lower, "drive": big}
    hardware = {}

    # Passing a bore through an empty chassis window is not evidence of attachment.
    # Require solid annular seating on both sides of the retained sheet, too.
    def seat(sheet, x, y, z):
        annulus = bore(3.5, 0.2, (x, y, z)) - bore(1.75, 0.4, (x, y, z - 0.1))
        if overlap(sheet, annulus) < annulus.volume - 0.001:
            raise ValueError(f"Incomplete M3 landing at {x},{y},{z}")

    def joint(x, y, kind):
        # Head below for shelf. The other screws go down. Use an enclosing
        # cylinder for the nyloc, two Ø7 washers except at flush countersinks.
        bottom, top, length = {
            "sled": (-6, 4, 16),
            "foot": (-6, 4, 16),
            "shelf": (-6, SHELF + 3, 55),
            "beam": (65, 79, 20),
        }[kind]
        sheet = deck if kind == "beam" else chassis
        seat(sheet, x, y, 75 if kind == "beam" else -6)
        seat(sheet, x, y, 78.8 if kind == "beam" else -0.2)
        if kind == "sled":
            seat(items["talentcell_sled"], x, y, 0)
            # 90 degree head, 6.4 mm OD, flush with the contact surface.
            head = Cone(1.5, 3.2, 1.7, align=(Align.CENTER, Align.CENTER, Align.MIN))
            clear(f"countersink {x} {y}", head.translate((x, y, 2.3)), obstacles)
            head_z, nut_z = top, bottom - 4.5
            tip = top - length
        elif kind == "shelf":
            seat(items["drive_tray"], x, y, top - 0.2)
            head_z, nut_z = bottom - 3.5, top
            tip = bottom - 0.5 + length
            clear(f"shelf nut tool {x} {y}", bore(5.5, 14, (x, y, top)), obstacles)
        else:
            frame = items["deck_frame_left" if y > 0 else "deck_frame_right"]
            seat(frame, x, y, bottom if kind == "beam" else top - 0.2)
            head_z, nut_z = top, bottom - 4.5
            tip = top + 0.5 - length
            if kind == "beam":
                clear(f"beam nut tool {x} {y}", bore(4.5, 12, (x, y, bottom - 12)), obstacles)
            else:
                clear(f"foot key {x} {y}", bore(2, 12, (x, y, top)), obstacles)
        key = f"{kind} {x},{y}"
        start, finish = (bottom - 0.5, tip) if kind == "shelf" else (tip, top)
        if (tip - (nut_z + 4.5) if kind == "shelf" else nut_z - tip) < 0.99:
            raise ValueError(f"{key} has insufficient nominal thread reach")
        envelope = bore(1.5, finish - start, (x, y, start))
        envelope += bore(3.5, 4.5, (x, y, nut_z))
        if kind != "sled":
            envelope += bore(3.5, 3.5, (x, y, head_z))
        clear(key, envelope, {**obstacles, "chassis": chassis, **hardware})
        hardware[key] = envelope

    for x, y in LOWER_FIXINGS:
        joint(x, y, "sled")
    for side in SIDES:
        for xs, y, name in ((FEET_X, 48, "foot"), (SHELF_X, 48, "shelf"), (TOP_X, 40, "beam")):
            for x in xs:
                joint(x, side * y, name)
    # Four 10 x 1.5 mm webbing loops. The front lower strap also passes
    # through both weight-relief openings and returns under the chassis.
    loops = {}
    for xs, y, under, over in ((LOWER_STRAPS, 46, 0, 33.7), (UPPER_STRAPS, 26, SHELF, 69.5)):
        for x in xs:
            z = -6 if x == -7 else under
            loop = block((10, 2 * y + 1.5, 1.5), (x, 0, z - 0.75))
            loop += block((10, 2 * y + 1.5, 1.5), (x, 0, over + 0.75))
            for side in SIDES:
                loop += block((10, 1.5, over - z), (x, side * y, (z + over) / 2))
            clear(f"strap at {x}", loop, {**obstacles, "chassis": chassis, **hardware})
            other = "drive" if xs == LOWER_STRAPS else "5 V"
            clear("opposite strap", loop, {other: withdrawals[other]})
            loops[f"strap {x}"] = loop
    for key, sweep in withdrawals.items():
        clear(key + " pull past hardware", sweep, hardware)
    print(f"Checked {len(hardware)} joints, four straps, both extractions and rear exits.")
    return hardware, loops


def review_step(items, hardware, loops):
    """Separate, named bodies in the installed frame. Keep P6 removable in the viewer."""
    shapes = []

    def add(name, solid, color):
        solid.label = name
        solid.color = Color(color)
        shapes.append(solid)

    add("P5 chassis", base.body_parts()["existing_chassis"], "#9AAABA")
    add("P6 deck", base.body_parts()["existing_deck"].translate((0, 0, 15)), "#95A6B6")
    add("PCA9685 trial mount", pca.plate().translate((48, 0, 4)), "#605593")
    add("Pan base", pan.base(), "#78848B")
    add("TalentCell case", battery_envelope(TALENTCELL), "#12A489")
    add("3S case", battery_envelope(DRIVE_PACK), "#F0AD4C")
    for side in SIDES:
        add(f"Controller riser {side}", pca.spacer().translate((48, 32 * side, 0)), "#605593")
        for x in (-16, 32):
            bracket = base.bracket().translate((x, 0, 0))
            add(f"Bracket {x} {side}", bracket if side > 0 else bracket.mirror(Plane.XZ), "#708094")
    for name, solid in installed(items).items():
        add(name, solid, "#35659B" if name.startswith("deck") else "#567693")
    for name, shape in hardware.items():
        add(name + " envelope", shape, "#B6C3C8")
    for name, shape in loops.items():
        add(name, shape, "#353E49")
    path = OUT / "layout.step"
    export_step(Compound(children=shapes), str(path))
    path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")


def printable(name, part):
    if name.startswith("deck_frame"):
        part = part.rotate(Axis.X, -90 if name.endswith("_left") else 90)
    p = part.bounding_box().min
    return part.translate((-p.X, -p.Y, -p.Z))


def main():
    items = parts()
    hardware, loops = check(items)
    for name, item in items.items():
        output = printable(name, item)
        for ext in ("stl", "step"):
            (OUT / ext).mkdir(parents=True, exist_ok=True)
        path = OUT / "step" / (name + ".step")
        export_step(output, str(path))
        path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")
        restored = import_step(str(path))
        if (
            not restored.is_valid
            or len(restored.solids()) != 1
            or abs(restored.volume - item.volume) > 0.001
            or (restored.bounding_box().size - output.bounding_box().size).length > 0.001
        ):
            raise ValueError(f"STEP round trip differs for {name}")
        mesh = OUT / "stl" / (name + ".stl")
        export_stl(output, str(mesh), tolerance=0.025, angular_tolerance=0.1)
        print(name, validate_stl(mesh, item.volume), output.bounding_box().size)
    review_step(items, hardware, loops)


if __name__ == "__main__":
    main()
