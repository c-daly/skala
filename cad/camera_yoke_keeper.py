"""Full P14 replacement. Coordinates are Skala's yaw frame in millimetres."""

from pathlib import Path

from build123d import Axis, Compound, Plane, Polygon, export_step, export_stl, extrude
import manifold3d as manifold
import numpy as np

import sensors_s1 as camera
from export_s0_fit import validate_stl

OUT = Path(__file__).resolve().parent / "out"
SCREW_X = (-16.2, 24.3)
SCREW_Z = 56.0
TILT_Z = camera.TILT_Z
BODY_BOTTOM = TILT_Z - 6.2
NAMES = ("camera_yoke_nut_last_s1", "camera_yoke_retainer_s1")
PLATE = "camera_yoke_complete_plate_s1"


def block(x0, x1, y0, y1, z0, z1):
    return camera.box(
        (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    )


def prism(x0, x1, yz):
    face = Plane.YZ * Polygon(*yz, align=None)
    return extrude(face, amount=x1 - x0, dir=(1, 0, 0)).translate((x0, 0, 0))


def parts():
    # Keep the original horn seat, floor and opposite pivot exactly as built.
    yoke = camera.pan_yoke() - block(-22, 31, 27.9, 32.1, 37, 89)
    yoke += block(-21, 29, 22, 32, 33, 37)
    # The lower holes cross a flat 3.5 mm land. The widening above it
    # rises 3 mm in 4 mm of height when printed floor down.
    wall = prism(
        -21,
        29,
        [
            (25.5, 37),
            (29, 37),
            (29, 61),
            (32, 65),
            (32, 79),
            (28, 79),
            (28, BODY_BOTTOM),
            (25.5, BODY_BOTTOM),
        ],
    )
    wall -= block(-6.5, 17.5, 25, 33, BODY_BOTTOM, 85)
    # Guide the outside ends of the ears, leaving a .35 mm side allowance.
    for x0, x1 in ((-21, -11.1), (22.1, 29)):
        wall += block(x0, x1, 25.5, 28, BODY_BOTTOM, 79)
    yoke += wall
    # The keeper drops over the motor. Its two flat legs overlap both ears.
    keeper = block(-20.2, 28.3, 22.5, 25.5, 51.5, 83)
    keeper -= block(-6.5, 17.5, 22, 26, 51, 78.55)
    # Rigid hooks wrap over the solid post tops as the keeper is lowered.
    # The 45-degree underside prints with the keeper's broad inner face down.
    for x in SCREW_X:
        keeper += prism(
            x - 2.75,
            x + 2.75,
            [
                (25.5, 79.35),
                (32.35, 79.35),
                (34.8, 76.9),
                (35.6, 76.9),
                (35.6, 83),
                (25.5, 83),
            ],
        )
        hole = camera.cyl(1.2, 20, (x, 18, SCREW_Z), "y")
        yoke -= hole
        keeper -= hole
    return yoke, keeper


def clear(first, second, label):
    if (first & second).volume > 0.001:
        raise ValueError(f"Interference: {label}")


def check_fit(yoke, keeper):
    servo = camera.tilt_servo()
    clear(yoke, servo, "seated MG90S")
    clear(keeper, servo, "retainer against ears")
    clear(yoke, keeper, "retainer seated")
    for label, x0, x1, y0, y1, z0 in (
        ("body", -5.9, 16.9, 22, 44.5, BODY_BOTTOM),
        ("ears", -10.75, 21.75, 25.5, 28, BODY_BOTTOM),
        ("shaft", -3, 3, 16, 22, TILT_Z - 3),
        ("lead", -30, 40, 36, 46, BODY_BOTTOM),
    ):
        clear(yoke, block(x0, x1, y0, y1, z0, 115), label + " drop path")
    # During the keeper's downward stroke the seated body extends downward
    # in its frame. Check the continuous swept envelopes, including hooks.
    for label, x0, x1, y0, y1, z1 in (
        ("body", -5.9, 16.9, 22, 44.5, 78.2),
        ("ears", -10.75, 21.75, 25.5, 28, 78.2),
        ("shaft", -3, 3, 16, 22, 75),
        ("lead", -30, 40, 36, 46, 78.2),
        ("left post", -21, -11.1, 25.5, 32, 79),
        ("right post", 22.1, 29, 25.5, 32, 79),
        ("wall", -21, 29, 28, 32, 79),
    ):
        clear(
            keeper, block(x0, x1, y0, y1, 0, z1), label + " during keeper installation"
        )
    # Check that hard stops catch all six directions of housing translation.
    for shift in [
        (0.8, 0, 0),
        (-0.8, 0, 0),
        (0, 0.3, 0),
        (0, -0.3, 0),
        (0, 0, 0.6),
        (0, 0, -0.3),
    ]:
        moved = servo.translate(shift)
        if (moved & yoke).volume + (moved & keeper).volume < 0.01:
            raise ValueError(f"Unrestrained housing in direction {shift}")
    hardware = []
    for x in SCREW_X:
        # Head-side and nut-side washers are each .5 mm thick.
        shank = camera.cyl(1, 10, (x, 22, SCREW_Z), "y")
        head = camera.cyl(2.25, 2.5, (x, 20, SCREW_Z), "y")
        nut = camera.cyl(2.5, 2.1, (x, 29, SCREW_Z), "y")
        for name, piece in (
            ("screw", shank),
            ("head and washer", head),
            ("nut and washer", nut),
        ):
            for obstacle in (yoke, keeper, servo):
                clear(piece, obstacle, name)
        for name, radius, lo, hi in (
            ("driver", 3, -70, 22),
            ("socket", 4.5, 29, 72),
            ("finger access", 7.5, 32, 68),
        ):
            access = camera.cyl(radius, hi - lo, (x, lo, SCREW_Z), "y")
            for obstacle in (yoke, keeper, servo):
                clear(access, obstacle, name)
        hardware.extend((head, shank, nut))
    cradle = camera.camera_cradle()
    for part in camera.camera_envelopes().values():
        cradle += part
    # Include the largest existing outer shank and both candidate inner
    # washer/nut positions on the separate passive M3 pivot.
    pivot = camera.cyl(1.5, 16, (0, -29.5, TILT_Z), "y")
    pivot += camera.cyl(3.5, 0.5, (0, -20, TILT_Z), "y")
    pivot += camera.cyl(3.5, 0.5, (0, -19.5, TILT_Z), "y")
    pivot += camera.cyl(3.15, 4.5, (0, -19.5, TILT_Z), "y")
    fixed = Compound([yoke, keeper, pivot, *hardware])
    for angle in range(-45, 31):
        clear(camera.tilt(cradle, angle), fixed, f"loaded P15 at {angle} degrees")


def main(out=OUT):
    yoke, keeper = parts()
    check_fit(yoke, keeper)
    ready = []
    for name, part in zip(NAMES, (yoke, keeper.rotate(Axis.X, 90))):
        if not part.is_valid or len(part.solids()) != 1:
            raise ValueError(name)
        bb = part.bounding_box()
        part = part.translate((-bb.min.X, -bb.min.Y, -bb.min.Z))
        part.label = name
        for kind in ("stl", "step"):
            (out / kind).mkdir(exist_ok=True, parents=True)
        export_step(part, str(out / "step" / (name + ".step")))
        path = out / "stl" / (name + ".stl")
        export_stl(part, str(path), tolerance=0.025, angular_tolerance=0.1)
        print(name, validate_stl(path, part.volume), flush=True)
        ready.append(part)
    # Offer a single STL containing exactly the two already-checked solids.
    second = ready[1].translate((ready[0].bounding_box().max.X + 8, 0, 0))
    plate = Compound([ready[0], second])
    plate_path = out / "stl" / (PLATE + ".stl")
    # Assemble the already validated triangles, keeping the exact bed planes.
    dtype = np.dtype(
        [("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")]
    )
    triangles = []
    for idx, name in enumerate(NAMES):
        raw = (out / "stl" / (name + ".stl")).read_bytes()
        faces = np.frombuffer(raw, dtype=dtype, offset=84).copy()
        if idx:
            faces["vertices"][:, :, 0] += ready[0].bounding_box().max.X + 8
        triangles.append(faces)
    faces = np.concatenate(triangles)
    plate_path.write_bytes(
        bytes(80) + len(faces).to_bytes(4, "little") + faces.tobytes()
    )
    data = np.frombuffer(plate_path.read_bytes(), dtype=dtype, offset=84)
    points, indices = np.unique(
        data["vertices"].reshape(-1, 3), axis=0, return_inverse=True
    )
    mesh = manifold.Manifold(
        manifold.Mesh(points, indices.reshape(-1, 3).astype(np.uint32))
    )
    shells = sorted(mesh.decompose(), key=lambda s: s.bounding_box()[0])
    if mesh.status() != manifold.Error.NoError or len(shells) != 2:
        raise ValueError("The exported plate must have two closed parts")
    for shell, part in zip(shells, ready):
        if (
            shell.bounding_box()[2] != 0
            or abs(shell.volume() - part.volume) > 0.001 * part.volume
        ):
            raise ValueError("Plate geometry differs from individual part")
        for height in np.arange(0.1, shell.bounding_box()[5], 0.2):
            if shell.slice(float(height)).area() <= 0:
                raise ValueError(f"Empty printed layer at {height} mm")
    print(
        "Two bed-flat shells; 0.20 mm sections passed. Plate (mm):",
        plate.bounding_box().size,
        flush=True,
    )


if __name__ == "__main__":
    main()
