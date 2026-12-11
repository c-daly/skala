"""Trial mount for a 43 x 21 mm, two-hole LM2596 module.

The public board outline does not identify the owned module. Board slots accept
holes near the opposite long edges, 6-6.5 mm from the ends. Print and check
the actual board before fastening anything to the robot.
"""
from pathlib import Path

from build123d import Align, Box, Cylinder, export_step, export_stl

from export_s0_fit import validate_stl


HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
CHASSIS_X = 48.0
CHASSIS_Y = (-32.0, 32.0)
BOARD_X = (-8.0, 8.0)
BOARD_Y = (-15.0, 15.0)


def box(size, centre):
    return Box(*size).translate(centre)


def hole(radius, height, x, y, z):
    return Cylinder(radius, height, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((x, y, z))


def overlap(first, second):
    common = first & second
    return common.volume if common is not None else 0


def plate():
    # Flat underside prints without supports. Four small raised pads contact
    # only the PCB mounting regions, leaving solder joints clear below.
    part = box((29, 74, 3), (0, 0, 1.5))
    for x in BOARD_X:
        for y in BOARD_Y:
            part += box((5.8, 12, 4), (x, y, 5))
            part -= box((2.6, 8, 9), (x, y, 3.5))
    for y in CHASSIS_Y:
        part -= hole(1.7, 5, 0, y, -1)
    return part


def spacer():
    # One spacer at each chassis fixing leaves 4 mm for board-fixing nuts
    # beneath the plate. The board stands 11 mm above the chassis top.
    return hole(4, 4, 0, 0, 0) - hole(1.7, 6, 0, 0, -1)


def check():
    p, s = plate(), spacer()
    assert p.is_valid and len(p.solids()) == 1
    assert s.is_valid and len(s.solids()) == 1
    assert p.bounding_box().size.X == 29 and p.bounding_box().size.Y == 74
    assert p.bounding_box().size.Z == 7 and s.bounding_box().size.Z == 4

    import staged_base
    import camera_pan_base_rear_exit

    chassis = staged_base.body_parts()["existing_chassis"]
    installed = p.translate((CHASSIS_X, 0, 4))
    # Check the two chosen existing chassis holes and nearby hardware envelope.
    for y in CHASSIS_Y:
        assert overlap(chassis, hole(1.5, 6, CHASSIS_X, y, -6)) < .001
    assert overlap(installed, chassis) < .001
    assert overlap(installed, camera_pan_base_rear_exit.base()) < .001
    assert overlap(installed, staged_base.body_parts()["motor_battery_envelope"]) < .001
    reference_board_envelope = box((21, 43, 14), (CHASSIS_X, 0, 18))
    assert overlap(reference_board_envelope, camera_pan_base_rear_exit.base()) < .001
    assert overlap(reference_board_envelope, staged_base.body_parts()["existing_deck"]) < .001
    return p, s


def main():
    for name, part in zip(("lm2596_mount_43x21_trial", "lm2596_mount_spacer_4mm"), check()):
        for extension in ("step", "stl"):
            (OUT / extension).mkdir(parents=True, exist_ok=True)
        export_step(part, str(OUT / "step" / f"{name}.step"))
        mesh = OUT / "stl" / f"{name}.stl"
        export_stl(part, str(mesh), tolerance=.025, angular_tolerance=.1)
        print(name, validate_stl(mesh, part.volume), flush=True)


if __name__ == "__main__":
    main()
