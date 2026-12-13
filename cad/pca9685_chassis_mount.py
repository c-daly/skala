"""Slotted trial mount for a 16-channel PCA9685 breakout.

Uses the existing lower-chassis holes at robot X=48, Y=+/-32 mm. The slots
span two published PCA9685 board patterns; they are not a measurement of the
owned board. Print and check the board, hardware, leads, and deck before use.
"""

from pathlib import Path

from build123d import Align, Axis, Box, Cylinder, export_step, export_stl, fillet

from export_s0_fit import validate_stl


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "cad/out"
CHASSIS_X = 48.0
CHASSIS_Y = (-32.0, 32.0)
# The board is 1 mm rearward of the two chassis fasteners, leaving clearance
# between a small M3 head/washer and the PCB fixing pads.
BOARD_OFFSET_X = -1.0
# Published examples: approximately 55.88 x 15.75 and 56.7 x 19.3 mm.
BOARD_PITCH_Y = (-28.35, 28.35)
BOARD_PITCH_X = (-9.65, 9.65)


def hole(radius, height, xyz):
    return Cylinder(radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate(xyz)


def overlap(a, b):
    intersection = a & b
    return intersection.volume if intersection is not None else 0


def plate():
    part = Box(40, 76, 3, align=(Align.CENTER, Align.CENTER, Align.MIN))
    part = fillet(part.edges().filter_by(Axis.Z), 3)
    # Raised corner pads support the PCB clear of underside solder joints.
    for x in (-9.8, 7.75):
        for y in BOARD_PITCH_Y:
            part += Box(8, 7, 4, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((x, y, 3))
            part -= Box(4.4, 3.2, 9, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((x, y, -1))
    for y in CHASSIS_Y:
        part -= hole(1.7, 9, (0, y, -1))
    return part


def spacer():
    # Board-fixing nuts need room beneath the plate.
    return hole(4, 4, (0, 0, 0)) - hole(1.7, 6, (0, 0, -1))


def check():
    import camera_pan_base_rear_exit as pan
    import staged_base as base

    part, stand = plate(), spacer()
    assert part.is_valid and len(part.solids()) == 1
    assert stand.is_valid and len(stand.solids()) == 1
    assert abs(part.bounding_box().size.X - 40) < 1e-6
    assert abs(part.bounding_box().size.Y - 76) < 1e-6
    assert abs(part.bounding_box().size.Z - 7) < 1e-6
    for short_pitch, long_pitch in ((15.75, 55.88), (19.3, 56.7)):
        for sign_x in (-1, 1):
            for sign_y in (-1, 1):
                x = BOARD_OFFSET_X + sign_x * short_pitch / 2
                y = sign_y * long_pitch / 2
                # An M2 shank plus a small print allowance passes the slot.
                assert overlap(part, hole(1.1, 9, (x, y, -1))) < .001
                pad_x = -9.8 if sign_x < 0 else 7.75
                # A 5 mm washer footprint remains over the raised pad.
                assert abs(x - pad_x) + 2.5 < 4
                assert abs(y - sign_y * 28.35) + 2.5 < 3.5

    chassis = base.body_parts()["existing_chassis"]
    installed = part.translate((CHASSIS_X, 0, 4))
    for y in CHASSIS_Y:
        # The retained chassis hole must be open through both surfaces.
        assert overlap(chassis, hole(1.5, 6, (CHASSIS_X, y, -6))) < .001
        assert overlap(part, hole(1.5, 9, (0, y, -1))) < .001
    assert overlap(installed, chassis) < .001
    assert overlap(installed, pan.base()) < .001
    assert overlap(installed, base.body_parts()["motor_battery_envelope"]) < .001

    # Fit envelopes for two publicly documented board outlines. These checks
    # only cover the PCB rectangle, not terminal blocks, plugs, or capacitor.
    for width, length in ((25.4, 62.23), (25.3, 62.7)):
        board = Box(width, length, 1.6, align=(Align.CENTER, Align.CENTER, Align.MIN))
        board = board.translate((CHASSIS_X + BOARD_OFFSET_X, 0, 11))
        assert overlap(board, pan.base()) < .001
        assert overlap(board, base.body_parts()["existing_deck"]) < .001
    return part, stand


def main():
    for name, solid in zip(("pca9685_mount_trial", "pca9685_mount_spacer_4mm"), check()):
        for extension in ("stl", "step"):
            (OUT / extension).mkdir(parents=True, exist_ok=True)
        step_path = OUT / "step" / f"{name}.step"
        export_step(solid, str(step_path))
        # OCCT emits trailing spaces on many STEP records; normalize the
        # export so the checked-in editable file passes Git whitespace checks.
        step_path.write_text("\n".join(line.rstrip() for line in step_path.read_text().splitlines()) + "\n")
        path = OUT / "stl" / f"{name}.stl"
        export_stl(solid, str(path), tolerance=.025, angular_tolerance=.1)
        print(name, validate_stl(path, solid.volume), flush=True)


if __name__ == "__main__":
    main()
