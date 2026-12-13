"""Two-battery deck fit articles for the S1 chassis.

Robot coordinates: X forward, Y left, chassis top Z=0.  The TalentCell sits
crosswise at the rear; the XT60 pack sits on a second deck below the main one.
Published battery sizes are nominal.  Check the owned cases and plugs before
mobile use.  Run: .venv/bin/python cad/two_battery_deck.py
"""
from pathlib import Path

from build123d import Align, Axis, Box, Cone, Cylinder, Plane, export_step, export_stl

from export_s0_fit import validate_stl
import staged_base

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
MAIN_UNDERSIDE = 75.0
SUBDECK_BOTTOM = 36.0
TALENTCELL = (-78.0, 0.0, 3.0, 84.0, 162.0, 28.7)
DRIVE_PACK = (-8.0, 0.0, 39.0, 105.0, 32.2, 23.5)


def block(size, center):
    return Box(*size).translate(center)


def bore(radius, height, center):
    return Cylinder(radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate(center)


def overlap(a, b):
    c = a & b
    return 0 if c is None else c.volume


def battery_envelope(spec):
    x, y, z, length, width, height = spec
    return block((length, width, height), (x, y, z + height / 2))


def main_side_support(side):
    """Two posts and rear deck beam; broad XZ face lies on the print bed."""
    y = side * 40
    part = block((152, 10, 8), (-32, y, 71))  # X -108..44, Z 67..75
    for x in (-28, 20):
        part += block((8, 10, 75), (x, y, 37.5))
        # The front foot points rearward to clear the PCA9685 plate at X=48.
        direction = 1 if x < 0 else -1
        part += block((28, 10, 4), (x + direction * 10, y, 2))
        for hx in (x + direction * 12, x + direction * 20):
            part -= bore(1.7, 8, (hx, y, -1))
    # Two beam fixings near the rear and two between posts; nuts stay below.
    for x in (-96, -64, -8, 8, 32):
        part -= bore(1.7, 10, (x, y, 66))
    # Optional open tie point: use only if the real motor lead reaches with slack.
    hole = Cylinder(1.6, 12).rotate(Axis.X, 90).translate((-28, y, 49))
    part -= hole
    return part


def subdeck():
    part = block((120, 64, 3), (-8, 0, 37.5))  # -68..52, Z36..39
    # Low side rails and end guards locate, but do not squeeze, the soft pack.
    for y in (-21.5, 21.5):
        part += block((114, 3, 6), (-8, y, 42))
        part += block((3, 9, 6), (-65.5, y, 42))
    part += block((3, 40, 6), (49.5, 0, 42))
    for x in (-24, 16):
        for y in (-24, 24):
            part -= bore(1.7, 5, (x, y, 35))
    # Two removable hook-and-loop straps pass beneath the pack and over it.
    for x in (-40, 10):
        for y in (-26, 26):
            part -= block((12, 4, 5), (x, y, 37.5))
    return part


def subdeck_spacer():
    return bore(5, 36, (0, 0, 0)) - bore(1.7, 38, (0, 0, -1))


def talentcell_rail(side):
    y = side * 64
    part = block((86, 12, 3), (-83, y, 1.5))  # X -126..-40
    # End stops leave 3 mm nominal clearance to each short case edge.
    part += block((3, 12, 10), (-124.5, y, 8))
    # One side guard per rail, 1 mm clear of the nominal battery case.
    part += block((20, 16, 3), (-112, side * 77, 1.5))
    part += block((20, 3, 10), (-112, side * 83.5, 8))
    for x in (-96, -72, -48):
        part -= bore(1.7, 5, (x, y, -1))
        part -= Cone(1.7, 3.2, 1.6, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((x, y, 1.4))
    return part


def talentcell_center_rail():
    part = block((96, 12, 3), (-78, 0, 1.5))  # X -126..-30
    for x in (-124.5, -31.5):
        part += block((3, 12, 10), (x, 0, 8))
    for x in (-96, -72, -48):
        part -= bore(1.7, 5, (x, 0, -1))
        part -= Cone(1.7, 3.2, 1.6, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((x, 0, 1.4))
    return part


def parts():
    return {
        "deck_side_support_L": main_side_support(1),
        "deck_side_support_R": main_side_support(-1),
        "drive_battery_subdeck": subdeck(),
        "subdeck_spacer": subdeck_spacer(),
        "talentcell_rail_L": talentcell_rail(1),
        "talentcell_rail_R": talentcell_rail(-1),
        "talentcell_center_rail": talentcell_center_rail(),
    }


def check(items):
    import pca9685_chassis_mount as pca

    body = staged_base.body_parts()
    pack = battery_envelope(TALENTCELL)
    drive = battery_envelope(DRIVE_PACK)
    deck = body["existing_deck"].translate((0, 0, 15))
    brackets = [staged_base.bracket().translate((x, 0, 0)) for x in (-16, 32)]
    brackets += [p.mirror(Plane.XZ) for p in brackets]
    for item in [pack, drive, *items.values()]:
        assert item.is_valid and len(item.solids()) == 1
    for name, item in items.items():
        assert overlap(item, pack) < 0.01, (name, "TalentCell")
        assert overlap(item, drive) < 0.01, (name, "drive pack")
        for bracket in brackets:
            assert overlap(item, bracket) < 0.01, (name, "track bracket")
    for bracket in brackets:
        assert overlap(pack, bracket) < 0.01
        assert overlap(drive, bracket) < 0.01
    assert overlap(pack, drive) < 0.01
    assert overlap(pack, deck) < 0.01
    assert overlap(drive, deck) < 0.01
    controller_plate = pca.plate().translate((pca.CHASSIS_X, 0, 4))
    controller_spacers = [pca.spacer().translate((pca.CHASSIS_X, y, 0)) for y in pca.CHASSIS_Y]
    for name, item in items.items():
        assert overlap(item, controller_plate) < 0.01, (name, "PCA9685 plate")
        for spacer in controller_spacers:
            assert overlap(item, spacer) < 0.01, (name, "PCA9685 spacer")
    assert overlap(pack, controller_plate) < 0.01
    assert overlap(drive, controller_plate) < 0.01
    for side in (-1, 1):
        carrier = staged_base.to_robot(staged_base.carrier(), side)
        assert overlap(pack, carrier) < 0.01
        for name, item in items.items():
            assert overlap(item, carrier) < 0.01, (name, "track carrier")
        for x in (-96, -64, -8, 8, 32):
            assert overlap(deck, bore(1.5, 6, (x, side * 40, 74))) < 0.01
            # A 7 mm socket/washer access cylinder reaches the underside nut.
            assert overlap(items["deck_side_support_L" if side > 0 else "deck_side_support_R"],
                           bore(3.5, 7, (x, side * 40, 60))) < 0.01
        for x in (-16, -8, 0, 8):
            assert overlap(body["existing_chassis"], bore(1.5, 8, (x, side * 40, -7))) < 0.01
            assert overlap(items["deck_side_support_L" if side > 0 else "deck_side_support_R"],
                           bore(3.5, 6, (x, side * 40, 4))) < 0.01
            assert overlap(controller_plate, bore(3.5, 4.5, (x, side * 40, 4))) < 0.01
        for x in (-96, -72, -48):
            assert overlap(body["existing_chassis"], bore(1.5, 8, (x, side * 64, -7))) < 0.01
    for x in (-24, 16):
        for y in (-24, 24):
            spacer = items["subdeck_spacer"].translate((x, y, 0))
            assert overlap(spacer, pack) < 0.01
            assert overlap(spacer, drive) < 0.01
            assert overlap(spacer, items["drive_battery_subdeck"]) < 0.01
            assert overlap(spacer, controller_plate) < 0.01
            for controller_spacer in controller_spacers:
                assert overlap(spacer, controller_spacer) < 0.01
            assert overlap(body["existing_chassis"], bore(1.5, 8, (x, y, -7))) < 0.01
    for x in (-96, -72, -48):
        assert overlap(body["existing_chassis"], bore(1.5, 8, (x, 0, -7))) < 0.01
    assert pack.bounding_box().min.X == -120
    assert pack.bounding_box().min.Y == -81
    assert drive.bounding_box().max.Z < MAIN_UNDERSIDE - 10


def printable(name, part):
    # Both tall supports print on their broad side; all other parts print flat.
    if name.startswith("deck_side_support"):
        part = part.rotate(Axis.X, 90)
    bb = part.bounding_box()
    return part.translate((-bb.min.X, -bb.min.Y, -bb.min.Z))


def main():
    items = parts()
    check(items)
    for name, item in items.items():
        output = printable(name, item)
        for ext in ("stl", "step"):
            (OUT / ext).mkdir(parents=True, exist_ok=True)
        step_path = OUT / "step" / (name + ".step")
        export_step(output, str(step_path))
        # OCCT's STEP writer adds trailing spaces; normalize them for review.
        step_path.write_text("\n".join(line.rstrip() for line in step_path.read_text().splitlines()) + "\n")
        path = OUT / "stl" / (name + ".stl")
        export_stl(output, str(path), tolerance=0.025, angular_tolerance=0.1)
        print(name, validate_stl(path, item.volume), output.bounding_box().size)


if __name__ == "__main__":
    main()
