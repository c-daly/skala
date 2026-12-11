"""Rear-exit P13 for the short pan-servo lead. Installed frame: +X points forward."""
from pathlib import Path

from build123d import Axis, RegularPolygon, export_step, export_stl, extrude

import sensors_s1 as camera
from export_s0_fit import validate_stl


NAME = "camera_pan_base_rear_exit_s1"
BODY_X = camera.PAN_X - 5.5
FLANGES = (BODY_X - 13.75, BODY_X + 13.75)
SADDLE_X = 76
OUT = Path(__file__).resolve().parent / "out"


def servo():
    return camera.pan_servo().rotate(Axis((camera.PAN_X, 0, 0), (0, 0, 1)), 180)


def base():
    foot = camera.box((58, 64, 4), (101, 0, 2))
    for x, y in camera.CAMERA_FEET:
        foot -= camera.cyl(1.7, 8, (x, y, -2))
    foot += camera.box((40, 24, 21), (BODY_X, 0, 14.5))
    foot -= camera.box((23.6, 13, 27), (BODY_X, 0, 12.5))
    foot -= camera.box((33.3, 13, 4), (BODY_X, 0, 25))
    for x in FLANGES:
        foot -= camera.cyl(1.2, 27, (x, 0, -1))
        foot -= camera.cyl(3.2, 18, (x, 0, -1))
        pocket = extrude(RegularPolygon(4.2 / 3**.5, 6).rotate(Axis.Z, 30), amount=2)
        foot -= pocket.translate((x, 0, 17))

    # The straight rear passage is below the flange screw. An adjoining open
    # slot lets the insulated lead drop in sideways with its connector attached.
    foot -= camera.box((13, 15, 8), (87, -3.5, 10))
    foot -= camera.box((13, 6, 21), (87, -8, 16.5))

    # A transverse tie tunnel is accessible above the chassis after bolting down.
    foot += camera.box((7, 13, 4.5), (SADDLE_X, 0, 6.25))
    foot -= camera.box((3.6, 15, 2), (SADDLE_X, 0, 6))
    return foot


def check_fit(part):
    def clear(shape, name):
        overlap = (part & shape).volume
        if overlap > 0.001:
            raise ValueError(f"{name}: {overlap:.3f} mm³ of interference")

    clear(servo(), "installed pan servo")
    clear(camera.box((22.8, 12.4, 34), (BODY_X, 0, 23.5)), "body insertion from above")
    clear(camera.box((32.5, 12.4, 17), (BODY_X, 0, 31.5)), "flange insertion from above")
    for x, y in camera.CAMERA_FEET:
        clear(camera.cyl(1.5, 10, (x, y, -2)), "retained M3 chassis fixing")
    for x in FLANGES:
        clear(camera.cyl(1, 10, (x, 0, 15)), "M2 flange screw")
        nut = extrude(RegularPolygon(4 / 3**.5, 6).rotate(Axis.Z, 30), amount=1.6)
        clear(nut.translate((x, 0, 17)), "preloaded M2 nut")
        # A real flange sits on two strips either side of the shank.
        for y in (-3, 3):
            land = camera.box((2, 1.4, 1), (x, y, 22.5))
            if (land - part).volume > 0.001:
                raise ValueError("Missing flange seat")
    # Sweep a 5 × 2.4 mm lead down the open slot, across into its rear
    # passage, then directly rearward over the saddle at the installed height.
    clear(camera.box((12, 5, 25), (87, -8, 21)), "top entry for the lead")
    clear(camera.box((12, 13, 2.4), (87, -4, 10)), "side loading into rear passage")
    clear(camera.box((31, 5, 2.4), (76.5, 0, 10)), "rearward cable run")
    clear(camera.box((2.5, 16, 1.4), (SADDLE_X, 0, 6)), "transverse tie access")
    saddle_roof = camera.box((3.6, 11, 1), (SADDLE_X, 0, 7.8))
    if (saddle_roof - part).volume > 0.001:
        raise ValueError("Missing cable support above tie tunnel")
    # All rotating P14 geometry is above its floor at Z=33. Use a solid
    # cylinder to bound that footprint at every yaw angle.
    clear(camera.cyl(60, 54, (camera.PAN_X, 0, 33)), "full pan sweep over the base")


def main():
    part = base()
    if not part.is_valid or len(part.solids()) != 1:
        raise ValueError("Invalid P13 solid")
    check_fit(part)
    origin = part.bounding_box().min
    bed = part.translate((-origin.X, -origin.Y, -origin.Z))
    bed.label = NAME
    for ext in ("step", "stl"):
        (OUT / ext).mkdir(parents=True, exist_ok=True)
    export_step(bed, str(OUT / "step" / f"{NAME}.step"))
    mesh = OUT / "stl" / f"{NAME}.stl"
    export_stl(bed, str(mesh), tolerance=.025, angular_tolerance=.1)
    print(NAME, validate_stl(mesh, bed.volume))


if __name__ == "__main__":
    main()
