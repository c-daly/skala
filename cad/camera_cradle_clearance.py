"""P15 camera cradle with a clear service path to the tilt horn. All lengths are mm."""

from pathlib import Path
import math

from build123d import (
    Axis,
    Compound,
    Plane,
    Polygon,
    export_step,
    export_stl,
    extrude,
    import_step,
)

import sensors_s1 as camera
from camera_yoke_keeper import parts as yoke_parts, block, SCREW_X, SCREW_Z
from export_s0_fit import validate_stl

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
NAME = "camera_cradle_horn_clearance_s1"
Z = camera.TILT_Z
CAMERA_OFFSET = (-2, 0, 14)


def axle(radius, x, y0, y1, dz=0):
    return camera.cyl(radius, y1 - y0, (x, y0, Z + dz), "y")


def cradle():
    # Flat print face at X=-13. The U opening below the posts serves the
    # horn nuts, spline screw and passive pivot with the board installed.
    part = block(-13, -10, -23.5, 17, Z + 7, Z + 31.5)
    part -= block(-14, -9, -8, 8, Z + 6, Z + 27.8)
    for y in (-23.5, 14):
        profile = Plane.XZ * Polygon(
            (-13, Z - 9),
            (-9, Z - 13),
            (3, Z - 13),
            (9, Z - 7),
            (9, Z + 5),
            (-7, Z + 21),
            (-10, Z + 29),
            (-13, Z + 29),
            align=None,
        )
        part += extrude(profile, amount=3, dir=(0, 1, 0)).translate((0, y, 0))
        part += axle(13, 0, y, y + 3)
    part -= axle(2.65, 0, -25, -19)
    part -= axle(1.6, 0, 13, 18)
    part -= axle(3.2, 0, 15.5, 18)
    for x in (-7.5, 7.5):
        part -= block(x - 2.7, x + 2.7, 13, 18, Z - 1.2, Z + 1.2)
    for y, dz in camera.CAMERA_HOLES:
        z = Z + CAMERA_OFFSET[2] + dz
        part += camera.cyl(2.25, 8, (-10, y, z), "x")
        part -= camera.cyl(1.2, 13, (-14, y, z), "x")
    return part


def clear(a, b, what):
    overlap = (a & b).volume
    if overlap > 0.001:
        raise ValueError(f"{what}: {overlap:.4f} mm³ overlap")


def horn_hardware(x):
    # Socket/driver side faces the motor. A 2.5 mm horn plate fits between
    # Y17 and Y19.5. Tip of M2x10 is at Y10 and the nut is on the ear's inside.
    return Compound(
        [
            axle(1, x, 10, 20),
            axle(2.25, x, 19.5, 20),
            axle(2, x, 20, 21.6),
            axle(2.25, x, 13.5, 14),
            axle(2.32, x, 11.9, 13.5),
        ]
    )


def board_fixings():
    stack = []
    for y, dz in camera.CAMERA_HOLES:
        z = Z + CAMERA_OFFSET[2] + dz

        def along_x(r, start, stop):
            return camera.cyl(r, stop - start, (start, y, z), "x")

        # Rear face of PCB on the posts at X=-2; washers under head and nut.
        stack.extend(
            [
                along_x(1, -16.38, -0.38),
                along_x(2.25, -0.88, -0.38),
                along_x(2, -0.38, 1.22),
                along_x(2.25, -13.5, -13),
                along_x(2.32, -15.1, -13.5),
            ]
        )
    return Compound(stack)


def check(part):
    # Regression control: the same inside approach hits the published P15.
    driver = axle(1.5, 0, -40, 14)
    if (camera.camera_cradle() & driver).volume < 1:
        raise ValueError("Original obstruction not reproduced")
    clear(part, driver, "straight 3 mm driver through empty passive bore")
    clear(
        part,
        axle(2.4, 0, -40, 14),
        "4.8 mm centre screw head entering from passive end",
    )
    # Check both ends and midpoint of each slot's specified usable screw radii.
    for side in (-1, 1):
        for radius in (6, 7.5, 9):
            x = side * radius
            clear(part, horn_hardware(x), "installed M2 horn hardware")
            clear(part, axle(1, x, 10, 45), "horn screw insertion from outside")
            clear(part, axle(2.5, x, 17, 45), "outer washer and driver access")
            clear(
                part,
                block(x - 4.5, x + 4.5, 10.5, 13.5, Z - 32, Z + 4.5),
                "nut and 9 mm wide spanner from below",
            )
            clear(
                part,
                block(x - 2.25, x + 2.25, 13.5, 14, Z - 32, Z + 2.25),
                "inside washer insertion",
            )
    clear(
        part,
        block(-5.5, 5.5, -19, -15, Z - 32, Z + 5.5),
        "passive nut/spanner access from below",
    )
    clear(part, axle(2.5, 0, -24, -19.5), "4.5 mm passive sleeve")
    camera_hw = board_fixings()
    clear(part, camera_hw, "four M2x16 camera stacks")
    for y, dz in camera.CAMERA_HOLES:
        z = Z + CAMERA_OFFSET[2] + dz
        clear(
            part,
            camera.cyl(3.5, 35, (-48, y, z), "x"),
            "7 mm socket to rear camera nut",
        )
    vendor = import_step(
        str(Path(camera.__file__).parent / "vendor/raspberrypi/camera3_standard.stp")
    )
    vendor = (
        vendor.rotate(Axis.Y, -90)
        .rotate(Axis.X, 180)
        .translate((-2, 12.5, Z + 14.4 + CAMERA_OFFSET[2]))
    )
    for item in vendor.solids():
        clear(part, item, "Raspberry Pi Camera Module 3 Standard STEP")
    # Check the optical board envelope and through-hole hardware in the
    # mounted sweep. Include both polarities of horn-slot extrema and the
    # mounted screw head on the inside of the driven ear.
    moving = [part, camera_hw, axle(2.4, 0, 12, 14)]
    moving.extend(horn_hardware(x) for x in (-9, -6, 6, 9))
    moving.extend(
        env.translate(CAMERA_OFFSET) for env in camera.camera_envelopes().values()
    )
    load = Compound(moving)
    yoke, keeper = yoke_parts()
    fixed = [
        yoke,
        keeper,
        camera.tilt_servo(),
        axle(1.5, 0, -29.5, -13.5),
        axle(3.5, 0, -19.5, -19),
        axle(3.2, 0, -19, -15),
    ]
    for x in SCREW_X:
        fixed.extend(
            (
                camera.cyl(2.25, 2.5, (x, 20, SCREW_Z), "y"),
                camera.cyl(1, 10, (x, 22, SCREW_Z), "y"),
                camera.cyl(2.5, 2.1, (x, 29, SCREW_Z), "y"),
            )
        )
    obstacles = Compound(fixed)
    for angle in range(-45, 31):
        clear(camera.tilt(load, angle), obstacles, f"assembled tilt at {angle} degrees")
    # A constant translation upwards envelopes an empty cradle/servo/horn
    # being top-loaded as a unit. Each slab bounds its own region in Y.
    for x0, x1, y0, y1, z0 in (
        (-13, 13, -23.5, 17, Z - 13),
        (-12, 12, 17, 21.6, Z - 3),
        (-5.9, 16.9, 22, 44.5, Z - 6.2),
        (-10.75, 21.75, 25.5, 28, Z - 6.2),
        (-3, 3, 16, 22, Z - 3),
        (-30, 40, 36, 46, Z - 6.2),
    ):
        clear(
            yoke,
            block(x0, x1, y0, y1, z0, 125),
            "vertical insertion before keeper/pivot",
        )
    # The rotor stays inboard of the moving keeper during its installation.
    if max(s.bounding_box().max.Y for s in moving) > 22.5:
        raise ValueError("Rotor crosses keeper insertion plane")
    # The end of a tall loaded cradle can approach the fixed sensor stack
    # when panning. Bound all orientations by a cylinder at the pan axis.
    body = load.bounding_box()
    max_xz = max(
        math.hypot(x, z - Z)
        for x in (body.min.X, body.max.X)
        for z in (body.min.Z, body.max.Z)
    )
    radius = math.hypot(max_xz, max(abs(body.min.Y), abs(body.max.Y)))
    sweep = camera.cyl(radius, 2 * max_xz, (camera.PAN_X, 0, Z - max_xz))
    fixed_stack = camera.sensor_static()
    fixed_stack.update(camera.U.installed())
    for name, shape in fixed_stack.items():
        if name not in ("pan_servo_envelope", "camera_base"):
            clear(sweep, shape, "fixed upper stack " + name)


def main(out=OUT):
    part = cradle()
    if not part.is_valid or len(part.solids()) != 1:
        raise ValueError("Invalid cradle solid")
    check(part)
    bed = part.rotate(Axis.Y, -90)
    low = bed.bounding_box().min
    bed = bed.translate((-low.X, -low.Y, -low.Z))
    bed.label = NAME
    for kind in ("stl", "step"):
        (out / kind).mkdir(exist_ok=True, parents=True)
    export_step(bed, str(out / "step" / (NAME + ".step")))
    path = out / "stl" / (NAME + ".stl")
    export_stl(bed, str(path), tolerance=0.025, angular_tolerance=0.1)
    print(path, validate_stl(path, bed.volume), bed.bounding_box().size, flush=True)


if __name__ == "__main__":
    main()
