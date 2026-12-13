"""One-piece P15 for the advertised 31.5 mm straight MG90S horn, in mm.

The horn is fixed directly to its spline by its own screw. Each arm enters the
open-sided recess in the moving cheek. The P14 walls and captured passive
sleeve bound sideways travel in the finished joint. No bolt passes through an arm.
"""

from pathlib import Path
import math
from build123d import (
    Axis,
    Compound,
    Plane,
    Polygon,
    SlotCenterToCenter,
    export_step,
    export_stl,
    extrude,
    import_step,
)

import sensors_s1 as camera
import camera_cradle_clearance as old
from camera_tilt_horn_clamp import TRACE, profile, installed_step
from camera_yoke_keeper import block, parts as yoke_parts, SCREW_X, SCREW_Z
from export_s0_fit import validate_stl

CAD = Path(camera.__file__).parent
OUT = CAD / "out"
NAME = "P15-cradle-integral-horn-seat"
Z = camera.TILT_Z
# The passive sleeve spans Y=-24 .. -19.5, the ear spans -23.5 .. -20.5.
FLOAT = (-0.5, 1.0)
FLOOR = 14.8
RIM = 20.45
# Bracket plausible installed positions separately from dimensions visible in the photo.
ARM_Y = (16.0, 18.4)
TEST_ARM_THICKNESS = 1.55


def plate(sketch, y0, y1):
    return extrude(Plane.XZ * sketch, amount=y1 - y0, dir=(0, 1, 0)).translate(
        (0, y0, Z)
    )


def local_box(x0, x1, y0, y1, z0, z1):
    return block(x0, x1, y0, y1, Z + z0, Z + z1)


def pocket():
    # Taper traced from the dimensioned straight horn. Round tips accommodate
    # its two slightly different arm lengths in either clocking orientation.
    tip = 14.45
    r = 2.1
    channel = profile([(-tip, r, r), (0, 3.5, 3.5), (tip, r, r)], FLOOR, 23)
    for z in (-tip, tip):
        channel += old.axle(r, 0, FLOOR, 23, z)
    return channel


def cradle():
    # Reuse the existing printed camera support, ribbon opening and passive
    # bearing geometry. Rebuild the complete driven side on the common base.
    body = old.cradle() - local_box(-20, 25, 14, 25, -25, 40)
    body += local_box(-13, -10, 14, 17, 7, 31.5)
    cheek = Polygon(
        (-13, -16),
        (-9, -18),
        (0, -17),
        (4, -13.5),
        (5, 0),
        (4.5, 13),
        (-7, 21),
        (-10, 29),
        (-13, 29),
        align=None,
    )
    body += plate(cheek, 14, 17)
    boss = plate(SlotCenterToCenter(27, 10.8, rotation=90), 13.2, RIM)
    # Taper the motor cheek onto the print plane rather than leaving a
    # cantilever along the first layer of the raised seat.
    ramp = Polygon(
        (-5.4, 14),
        (-4.6, 13.2),
        (9, 13.2),
        (9, 21),
        (-1.95, RIM),
        (-5.4, 17),
        align=None,
    )
    boss &= extrude(Plane.XY * ramp, amount=50).translate((0, 0, Z - 25))
    # A gently sloped relief clears the stationary raised gearbox. The
    # deep walls at the ends of the arms carry torque on both sides.
    relief = camera.cyl(11.6, 7, (0, 17.45, Z), "y")
    from build123d import Align, Cone

    lead = (
        Cone(11.6, 14.6, 3, align=(Align.CENTER, Align.CENTER, Align.MIN))
        .rotate(Axis.X, -90)
        .translate((0, 17.45, Z))
    )
    boss -= relief + lead
    body += boss
    body -= pocket()
    body -= old.axle(4.15, 0, 10, 24)
    return body


def sample_horn(y0, thickness=TEST_ARM_THICKNESS):
    return profile(TRACE, y0, y0 + thickness)


def clear(a, b, name):
    vol = (a & b).volume
    if vol > 0.0005:
        raise ValueError(f"{name}: {vol:.4f} mm3 overlap")


def catches(a, b, name):
    vol = (a & b).volume
    if vol < 0.02:
        raise ValueError(f"{name}: no bearing contact ({vol:.5f} mm3)")
    return vol


def verify_joint(part):
    # The largest conservative case profile is invariant about the tilt axis.
    tower = old.axle(11, 0, 19, 24)
    body = camera.tilt_servo()
    hw = old.board_fixings()
    clear(part, hw, "four camera fasteners")
    vendor = import_step(str(CAD / "vendor/raspberrypi/camera3_standard.stp"))
    vendor = (
        vendor.rotate(Axis.Y, -90)
        .rotate(Axis.X, 180)
        .translate((-2, 12.5, Z + 14.4 + old.CAMERA_OFFSET[2]))
    )
    for solid in vendor.solids():
        clear(part, solid, "vendor Camera Module 3 Standard")
    # A measured-sized screw head and raised hub can pass straight through
    # the central opening, avoiding any dependency on extra screw thread.
    clear(part, old.axle(4, 0, 11, 22), "8 mm centre relief")
    clear(part, block(-5.5, 5.5, -19, -15, Z - 32, Z + 5.5), "passive spanner")
    for y, dz in camera.CAMERA_HOLES:
        clear(
            part,
            camera.cyl(3.5, 35, (-48, y, Z + 14 + dz), "x"),
            "rear camera nut access",
        )
    # Raising a horn out of an open pocket increases clearance monotonically:
    # every level of the recessed outline is open up to its seating pose.
    datum = part.translate((0, FLOAT[1], 0))
    full_insert = sample_horn(ARM_Y[0], 32)
    for angle in (0, 180):
        clear(
            datum,
            camera.tilt(full_insert, angle),
            "straight horn insertion at closest ear position",
        )
    for dy in FLOAT:
        ear = part.translate((0, dy, 0))
        clear(ear, tower, "raised gearbox at travel limit")
        clear(ear, body, "servo body/shaft at zero tilt")
        for y0 in ARM_Y:
            arm = sample_horn(y0)
            for flip in (0, 180):
                clear(ear, camera.tilt(arm, flip), "seated horn")
                for angle in (-2, 2):
                    catches(
                        ear,
                        camera.tilt(arm, flip + angle),
                        "torque wall at lateral travel limit",
                    )
    # Check each arm separately in the least engaged pose, independently of
    # the hub. A strip just 1.5 mm deep must encounter the pocket in reversal.
    ear = part.translate((0, FLOAT[0], 0))
    for low, high in ((-17, -12), (12, 17)):
        end = sample_horn(ARM_Y[1], 1.5) & local_box(-8, 8, 16, 23, low, high)
        for a in (-2, 2):
            catches(ear, camera.tilt(end, a), "tip capture at maximum separation")
    # Physical stops bound the analysed displacement on both sides.
    yoke0, ret0 = yoke_parts()
    yoke = installed_step("camera_yoke_nut_last_s1", yoke0)
    ret = installed_step("camera_yoke_retainer_s1", ret0, Axis.X, 90)
    washer = old.axle(3.5, 0, -19.5, -19)
    catches(part.translate((0, -0.6, 0)), yoke, "shoulder stop")
    catches(part.translate((0, 1.1, 0)), washer, "washer stop")
    print(
        "Horn enters and catches both ways at both ends of 1.5 mm pivot travel.",
        flush=True,
    )
    return yoke, ret


def mesh(shape):
    import manifold3d as md
    import numpy as np

    vertices, faces = shape.tessellate(0.025, 0.08)
    points = np.array([tuple(v) for v in vertices]).round(6)
    uniq, indices = np.unique(points, axis=0, return_inverse=True)
    obj = md.Manifold(
        md.Mesh(uniq.astype("float32"), indices[np.array(faces)].astype("uint32"))
    )
    if obj.status() != md.Error.NoError:
        raise ValueError(str(obj.status()))
    return obj


def verify_sweep(part, yoke, ret):
    # Sample the full installed camera and hardware at bounded axial and angular intervals.
    import manifold3d as md

    fixed = [
        yoke,
        ret,
        camera.tilt_servo(),
        old.axle(3.5, 0, -19.5, -19),
        old.axle(3.2, 0, -19, -15),
        old.axle(2.5, 0, -24, -19.5),
        old.axle(1.5, 0, -29.5, -13.5),
        old.axle(11, 0, 19, 22),
    ]
    for x in SCREW_X:
        fixed.extend(
            (
                old.axle(2.25, x, 20, 22.5, SCREW_Z - Z),
                old.axle(2.5, x, 29, 31.1, SCREW_Z - Z),
            )
        )
    static = md.Manifold.batch_boolean([mesh(s) for s in fixed], md.OpType.Add)
    camera_parts = [
        part,
        old.board_fixings(),
        *[s.translate(old.CAMERA_OFFSET) for s in camera.camera_envelopes().values()],
    ]
    solids = [sub for obj in camera_parts for sub in obj.solids()]
    moving = md.Manifold.batch_boolean(
        [mesh(s) for s in solids], md.OpType.Add
    ).translate((0, 0, -Z))
    # Include endpoints plus intervals at 0.25 mm, allowing real face contact
    # at the two stops. Collision is measured as solid overlap in mm^3.
    for a in range(-45, 31):
        at = moving.rotate((0, a, 0)).translate((0, 0, Z))
        for i in range(7):
            dy = FLOAT[0] + 0.25 * i
            both = at.translate((0, dy, 0)) ^ static
            if both.volume() > 0.003:
                raise ValueError(f"loaded sweep {a} deg, {dy} mm: {both.volume():.4f}")
    # Straight top loading with horn on servo, both at neutral, passive pin and
    # servo retainer off. Conservative vertical slabs bound the whole stroke.
    clear(
        local_box(-13, 13, -24, 21.5, -19.2, 92), yoke, "vertical insertion of cradle"
    )
    for x0, x1, y0, y1 in (
        (-5.9, 16.9, 22, 44.5),
        (-10.75, 21.75, 25.5, 28),
        (-3, 3, 16, 22),
    ):
        clear(local_box(x0, x1, y0, y1, -6.2, 92), yoke, "vertical servo loading")
    max_xz = max(
        math.hypot(x, z - Z)
        for s in camera_parts
        for x in (s.bounding_box().min.X, s.bounding_box().max.X)
        for z in (s.bounding_box().min.Z, s.bounding_box().max.Z)
    )
    ymax = max(
        abs(v + f)
        for s in camera_parts
        for v in (s.bounding_box().min.Y, s.bounding_box().max.Y)
        for f in FLOAT
    )
    sweep = camera.cyl(
        math.hypot(ymax, max_xz), 2 * max_xz, (camera.PAN_X, 0, Z - max_xz)
    )
    stack = camera.sensor_static()
    stack.update(camera.U.installed())
    for name, s in stack.items():
        if name not in ("pan_servo_envelope", "camera_base"):
            clear(sweep, s, "fixed sensor stack " + name)
    print(
        "Loaded tilt sweep checked at 532 angle/axial positions, plus top loading and fixed upper stack.",
        flush=True,
    )


def main(out=OUT):
    part = cradle()
    if not part.is_valid or len(part.solids()) != 1:
        raise ValueError("P15 is not a single valid solid")
    yoke, ret = verify_joint(part)
    verify_sweep(part, yoke, ret)
    bed = part.rotate(Axis.Y, -90)
    bed = bed.translate(tuple(-v for v in bed.bounding_box().min))
    for sub in ("step", "stl"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    bed.label = NAME
    export_step(bed, str(out / "step" / (NAME + ".step")))
    stl = out / "stl" / (NAME + ".stl")
    export_stl(bed, str(stl), tolerance=0.025, angular_tolerance=0.1)
    print(stl, validate_stl(stl, bed.volume), bed.bounding_box().size, flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    main(parser.parse_args().out)
