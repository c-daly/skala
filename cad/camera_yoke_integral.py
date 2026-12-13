"""Replacement P14 swivel for the 31.5 mm straight MG90S horn.

Print a single yoke, reuse the existing open-top MG90S retainer. The pocket
takes torque. Two ordinary M2 washers on the inside overlap the arm edges at
their tips, capturing them axially. The stock centre screw seats in the horn.
"""

from pathlib import Path
import math
from build123d import (
    Align,
    Axis,
    Compound,
    Cone,
    Polygon,
    export_step,
    export_stl,
    extrude,
    import_step,
)
import manifold3d as md
import sensors_s1 as cam
import camera_pan_base_rear_exit as pan
import camera_cradle_integral as tilt
from camera_yoke_keeper import (
    parts as original_parts,
    block,
    SCREW_X,
    SCREW_Z,
)
from camera_tilt_horn_clamp import TRACE, profile, installed_step
from export_s0_fit import validate_stl

CAD = Path(cam.__file__).parent
OUT = CAD / "out"
NAME = "P14-pan-yoke-integral-horn-seat"
SEAT = 32.6
LAND = 35.4
FASTENERS = ((-3.4, -12.8), (3.4, 12.8))


def cylinder(x, y, z0, z1, r):
    return cam.cyl(r, z1 - z0, (x, y, z0))


def tapered_cut():
    # Use the same 31.5 mm arm pocket, turning its opening up on the pan floor.
    return (
        tilt.pocket()
        .translate((0, -tilt.FLOOR, -tilt.Z))
        .rotate(Axis.X, 90)
        .translate((0, 0, SEAT))
    )


def yoke():
    part, _ = original_parts()
    part += block(-13.5, 24.5, -28, 32, 31, 37)
    part += block(-21, 29, 22, 32, 31, 37)
    # Gearbox and hub relief, open from both faces. The upper opening gives
    # access to the stock screw. The two arm tips seat well outside the relief.
    part -= cylinder(0, 0, 30, 33.9, 11.8)
    part -= Cone(11.8, 7.8, 4, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate(
        (0, 0, 33.9)
    )
    part -= cylinder(0, 0, 33.9, 40, 7.8)
    part -= tapered_cut()
    for x, y in FASTENERS:
        # Top seats support a washer crossing the edge of each arm; retain
        # the 2.8 mm pocket height even when the nut is tightened fully.
        part -= cylinder(x, y, LAND, 39, 2.78)
        part -= cylinder(
            x, y, LAND + 0.5, 39, 4.2
        )  # Straight access for an 8 mm OD nut driver.
        part -= cylinder(x, y, 30, 32.45, 2.15)
        part -= cylinder(x, y, 30, 39, 1.15)
    return part


def bolt_set(x, y):
    screw = cylinder(x, y, 30.85, 32.45, 2) + cylinder(x, y, 32.45, 42.45, 1)
    washer = cylinder(x, y, LAND, LAND + 0.5, 2.25) - cylinder(
        x, y, LAND - 0.2, LAND + 0.7, 1.1
    )
    r = 4 / math.sqrt(3)
    shape = Polygon(
        *[
            (x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)))
            for a in range(0, 360, 60)
        ],
        align=None,
    )
    nut = extrude(shape, amount=1.6).translate((0, 0, LAND + 0.5)) - cylinder(
        x, y, LAND, LAND + 2.5, 1
    )
    return screw, washer, nut


def horn(bottom, thickness):
    return (
        profile(TRACE, 0, thickness)
        .translate((0, 0, -tilt.Z))
        .rotate(Axis.X, 90)
        .translate((0, 0, bottom))
    )


def verify(p):
    clear = tilt.clear
    catches = tilt.catches
    sets = [bolt_set(x, y) for x, y in FASTENERS]
    for bolts, (x, y) in zip(sets, FASTENERS):
        for item in bolts:
            clear(p, item, "M2 hardware fit")
        # Nuts go on whilst yoke is off the base, servo and cradle are out.
        clear(p, cylinder(x, y, 18, 30.85, 2), "driver from below")
        clear(p, cylinder(x, y, LAND + 0.5, 60, 4.0), "8 mm OD socket from above")
    clear(p, cylinder(0, 0, 30, 90, 3), "spline screw and straight driver")
    washers = Compound([s[1] for s in sets])
    mounted = Compound([v for group in sets for v in group])
    for flip in (0, 180):
        arm = horn(SEAT, 2.65).rotate(Axis.Z, flip)
        clear(p, arm, "advertised outline at pocket floor")
        clear(mounted, arm, "shanks beside horn")
        clear(p, horn(SEAT, 28).rotate(Axis.Z, flip), "horn insertion before washers")
        for a in (-2, 2):
            catches(arm.rotate(Axis.Z, a), p, "torque stop at either tip")
        for ylo, yhi in ((-17, -11), (11, 17)):
            thin = horn(LAND - 1.4, 1.4).rotate(Axis.Z, flip) & block(
                -5, 5, ylo, yhi, 30, 39
            )
            lifted = thin.translate((0, 0, 0.2))
            catches(lifted, washers, "each washer retains the thinnest arm")
            # Allow 0.1 mm radial clearance between screw and washer, moving away.
            for side in (-0.1, 0.1):
                catches(
                    lifted, washers.translate((side, 0, 0)), "washer bore tolerance"
                )
            foot = arm & block(-5, 5, ylo, yhi, 30, 39)
            catches(foot.translate((0, 0, -0.15)), p, "arm rests on floor ledge")
    # Check P13 against its exported STEP and keep its original rear-facing
    # servo. A separate conservative cylinder bounds the raised gearbox.
    base = installed_step(pan.NAME, pan.base()).translate((-cam.PAN_X, 0, 0))
    servo = pan.servo().translate((-cam.PAN_X, 0, 0))
    tower = cylinder(0, 0, 28, 32, 11)
    base_hw = [cylinder(x - cam.PAN_X, 0, 24.9, 27.2, 2.3) for x in pan.FLANGES]
    housing = md.Manifold.batch_boolean(
        [tilt.mesh(obj) for obj in (base, servo, tower, *base_hw)], md.OpType.Add
    )
    fix = Compound([p, mounted])
    spin = md.Manifold.batch_boolean(
        [tilt.mesh(s) for s in fix.solids()], md.OpType.Add
    )
    # Horn top 33.9..36.0, thickness 1.4..2.65. Lowest position bears on
    # the washers; highest bears on the two floor ledges.
    lift = (33.9 - LAND, 36.0 - 1.4 - SEAT)
    for yaw in range(-90, 91):
        rot = spin.rotate((0, 0, yaw))
        for dz in (lift[0], 0, lift[1]):
            if (rot.translate((0, 0, dz)) ^ housing).volume() > 0.003:
                raise ValueError(
                    f"P13/servo contact at yaw {yaw} and height offset {dz:.2f}"
                )
    print(
        "Checked 543 loaded pan-interface positions; each washer retains its own horn tip.",
        flush=True,
    )
    # Exercise all tilt combinations against the new P14 and the longest
    # permitted M2 screw projections. Accuracy of the bought servo remains conditional.
    _, ret = original_parts()
    tilt.verify_sweep(tilt.cradle(), p + mounted, ret)
    # At the greatest pan height, bound both pan and tilt against the fixed upper rig.
    moving = [
        tilt.cradle(),
        tilt.old.board_fixings(),
        *[s.translate(tilt.old.CAMERA_OFFSET) for s in cam.camera_envelopes().values()],
    ]
    extent = max(
        math.hypot(x, z - tilt.Z)
        for s in moving
        for x in (s.bounding_box().min.X, s.bounding_box().max.X)
        for z in (s.bounding_box().min.Z, s.bounding_box().max.Z)
    )
    side = max(
        abs(y + v)
        for s in moving
        for y in (s.bounding_box().min.Y, s.bounding_box().max.Y)
        for v in tilt.FLOAT
    )
    sweep = cam.cyl(
        math.hypot(side, extent),
        2 * extent + lift[1] - lift[0],
        (cam.PAN_X, 0, tilt.Z - extent + lift[0]),
    )
    stack = cam.sensor_static()
    stack.update(cam.U.installed())
    for name, s in stack.items():
        if name not in ("camera_base", "pan_servo_envelope"):
            clear(sweep, s, "head height against " + name)
            # Rigid yoke, servo and retainer are bounded at any yaw by their own cylinder.
    top_parts = [p, ret, cam.tilt_servo(), mounted]
    rad = max(
        math.hypot(x, y)
        for a in top_parts
        for x in (a.bounding_box().min.X, a.bounding_box().max.X)
        for y in (a.bounding_box().min.Y, a.bounding_box().max.Y)
    )
    ymin = min(a.bounding_box().min.Z for a in top_parts) + lift[0]
    ymax = max(a.bounding_box().max.Z for a in top_parts) + lift[1]
    rigid = cam.cyl(rad, ymax - ymin, (cam.PAN_X, 0, ymin))
    for name, s in stack.items():
        if name not in ("camera_base", "pan_servo_envelope"):
            clear(rigid, s, "fixed stack and P14 " + name)
    # The sides/retainer interface from the existing P14 are preserved exactly.
    orig, _ = original_parts()
    plus = (p - orig) & block(-35, 35, -40, 40, 38, 100)
    minus = (orig - p) & block(-35, 35, -40, 40, 38, 100)
    assert plus.volume + minus.volume < 1e-5


def main(out=OUT):
    p = yoke()
    if not p.is_valid or len(p.solids()) != 1:
        raise ValueError("invalid P14 solid")
    verify(p)
    bed = p.translate(tuple(-v for v in p.bounding_box().min))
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
