"""Retrofit the printed P15 with a horn cover and inner backing bar. Units are mm.

Reference: https://m.media-amazon.com/images/I/71He0vjWsdL._SL1500_.jpg
The straight horn is marked 31.5 mm. Transverse samples are from the end-on
view (417 pixels between tips, centre x=1210, y=392). Arm height, spline
engagement and screw-head protrusion still require a physical fit check.
"""

from pathlib import Path
from build123d import Axis, Compound, Plane, Polygon, export_stl, extrude, import_step
from camera_cradle_clearance import Z, NAME, axle, cradle, board_fixings, CAMERA_OFFSET
from camera_yoke_keeper import parts as yoke_parts, block, SCREW_X, SCREW_Z
import sensors_s1 as camera
from export_s0_fit import validate_stl
import math
import numpy as np
import manifold3d

CAD = Path(camera.__file__).parent
SCREWS = (-16.35, 16.35)
# Widths on either side of the horn centreline at distances along the arms.
TRACE = [
    (-15.41, 0.15, 0.15),
    (-15.35, 0.53, 0.53),
    (-15, 1.06, 1.06),
    (-14, 1.74, 1.81),
    (-12, 1.89, 2.04),
    (-11, 2.04, 2.12),
    (-10, 2.12, 2.19),
    (-8, 2.27, 2.34),
    (-6, 2.49, 2.57),
    (-4, 2.72, 2.72),
    (0, 3.17, 3.10),
    (4, 2.79, 2.72),
    (6, 2.57, 2.57),
    (8, 2.34, 2.42),
    (10, 2.19, 2.27),
    (11, 2.12, 2.19),
    (12, 1.96, 2.04),
    (13, 1.89, 1.96),
    (14, 1.81, 1.89),
    (15, 1.59, 1.66),
    (15.5, 1.28, 1.36),
    (16, 0.60, 0.60),
    (16.09, 0.15, 0.15),
]


def slab(x0, x1, y0, y1, z0, z1):
    return block(x0, x1, y0, y1, z0 + Z, z1 + Z)


def profile(rows, y0, y1):
    pts = [(right, Z + z) for z, left, right in rows]
    pts.extend((-left, Z + z) for z, left, right in reversed(rows))
    return extrude(
        Plane.XZ * Polygon(*pts, align=None), amount=y1 - y0, dir=(0, 1, 0)
    ).translate((0, y0, 0))


def hex_prism(x, across_flats, y0, y1):
    r = across_flats / math.sqrt(3)
    pts = [
        (x + r * math.cos(math.radians(a)), Z + r * math.sin(math.radians(a)))
        for a in range(30, 390, 60)
    ]
    return extrude(
        Plane.XZ * Polygon(*pts, align=None), amount=y1 - y0, dir=(0, 1, 0)
    ).translate((0, y0, 0))


def components():
    # The opening surrounds the raised gear housing, including during rotation.
    # Only the outside ends of the tapered arms run under the cover.
    ring = axle(19.7, 0, 17, 21.3) & slab(-20, 20, 16, 22, -14.25, 14.25)
    ring -= axle(11.6, 0, 16, 22)
    groove = [
        (z, r, r)
        for z, r in (
            (-17, 2.08),
            (-14, 2.13),
            (-12, 2.36),
            (-10, 2.51),
            (0, 3.55),
            (10, 2.51),
            (12, 2.36),
            (14, 2.13),
            (17, 2.08),
        )
    ]
    ring -= profile(groove, 16.5, 19.85)
    # Two shallow tabs lock rotation against the existing P15 slots.
    for side in (-1, 1):
        x = side * 7.5
        a, b = sorted((side * 5.4, side * 14))
        ring += slab(a, b, 17, 18.0, -2.15, 2.15)
        ring += slab(x - 2.25, x + 2.25, 15.7, 17.25, -0.99, 0.99)
    bar = slab(-19.1, 19.1, 11.8, 14, -3.45, 3.45) + axle(5.7, 0, 11.8, 14)
    bar -= slab(-6, 6, 11, 15, 4.0, 7)  # Clear the lower edge of the camera PCB.
    bar -= axle(3.25, 0, 11, 15)
    for x in SCREWS:
        ring -= hex_prism(x, 4.28, 18.8, 22)  # Captive nut, motor side.
        ring -= axle(1.15, x, 16, 22)
        bar -= axle(1.15, x, 11, 15)
    return ring, bar


def fasteners():
    items = []
    for x in SCREWS:
        items.extend(
            [
                axle(1, x, 11.3, 21.3),
                axle(2, x, 9.7, 11.3),
                axle(2.25, x, 11.3, 11.8),
                hex_prism(x, 4.0, 18.8, 20.4) - axle(1, x, 18.7, 20.5),
            ]
        )
    return Compound(items)


def installed_step(name, src, axis=None, ang=0):
    original = src.rotate(axis, ang) if axis else src
    part = import_step(str(CAD / "out/step" / (name + ".step"))).translate(
        tuple(original.bounding_box().min)
    )
    if axis:
        part = part.rotate(axis, -ang)
    assert abs(part.volume - src.volume) < 1e-5 and (part - src).volume < 1e-5
    return part


def clear(a, b, label):
    vol = (a & b).volume
    if vol > 1e-4:
        raise ValueError(f"{label}: {vol:.4f} mm3 overlap")


def catches(a, b, label):
    if (a & b).volume < 0.006:
        raise ValueError(f"{label}: missing mechanical stop")


def verify(ring, bar):
    y0, t0 = yoke_parts()
    ear = installed_step(NAME, cradle(), Axis.Y, -90)
    yoke = installed_step("camera_yoke_nut_last_s1", y0)
    ret = installed_step("camera_yoke_retainer_s1", t0, Axis.X, 90)
    hw = fasteners()
    for s in (ring, bar):
        assert s.is_valid and len(s.solids()) == 1
        clear(s, ear, "printed ear")
        clear(s, hw, "clamp hardware")
    clear(hw, ear, "M2 shanks past P15 rim")
    clear(ring, bar, "backing bar")
    clear(bar, axle(2.4, 0, -40, 14), "centre screw access")
    # The 2.5 mm thickness is a probe. The design permits up to 2.85 mm
    # from the ear face to the outer surface of the seated arms.
    h = profile(TRACE, 17, 19.5) + axle(3.3, 0, 17, 21.8)
    h -= axle(3.05, 0, 16, 22)
    for flip in (0, 180):
        h1 = camera.tilt(h, flip)
        for s in (ring, ear, hw, bar):
            clear(s, h1, "dimensioned horn outline")
        for d in (-2, 2):
            catches(camera.tilt(h1, d), ring, "rotation until contact")
        catches(h1.translate((0, 0.5, 0)), ring, "axial capture by roof")
        catches(h1.translate((0, -0.3, 0)), ear, "arm against ear")
    for a in (-3, 3):
        catches(camera.tilt(ring, a), ear, "positive tab engagement")
    for camera_part in [
        board_fixings(),
        *[s.translate(CAMERA_OFFSET) for s in camera.camera_envelopes().values()],
    ]:
        clear(Compound([ring, bar, hw, h]), camera_part, "camera and fasteners")
    for x in SCREWS:
        # Outside nuts are loaded while the cover is loose. Feed the two screws
        # and tighten from the camera side before fitting the yoke or board.
        clear(ear, axle(2.45, x, -45, 11.3), "driver through bare cradle")
        clear(ear, axle(2.25, x, -45, 11.8), "M2 screw head and washer insertion")
        clear(ring, hex_prism(x, 4.0, 18.8, 42), "outer nut insertion")
    # Bound the pictured raised housing as a solid cylinder centred on the shaft.
    # Its 11 mm radius bounds the offset lobe shown on the product. Start 3 mm
    # behind the nominal shaft tip, slightly closer than the advertised 3.2 mm.
    tower = axle(11, 0, 19, 22)
    for s in (ring, bar, hw):
        clear(s, tower, "raised gear housing")
    fixed_screws = [axle(2.25, x, 20, 22.5, SCREW_Z - Z) for x in SCREW_X]
    fixed = Compound([yoke, ret, camera.tilt_servo(), *fixed_screws])
    moving = Compound([ring, bar, hw, h])
    for angle in range(-45, 31):
        clear(camera.tilt(moving, angle), fixed, f"assembled at {angle} degrees")
    # Above insertion is at zero tilt, retainer and pivot removed.
    clear(slab(-19.7, 19.7, 9.3, 21.8, -16.1, 103), yoke, "vertical insertion")
    print(
        "76 tilt positions passed; clearance to modelled raised housing:",
        round(ring.distance_to(tower), 2),
        "mm",
    )
    return ear, h, hw


def mesh_pair(ring, bar, dest):
    dest.mkdir(parents=True, exist_ok=True)
    meshes = []
    offset = 0
    dtype = np.dtype(
        [("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attr", "<u2")]
    )
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        for i, s in enumerate((ring, bar)):
            # Servo-side flat face down for the cover, broad face down for the bar.
            bed = s.rotate(Axis.X, -90)
            bed = bed.translate(tuple(-v for v in bed.bounding_box().min))
            f = Path(scratch) / f"{i}.stl"
            export_stl(bed, str(f), tolerance=0.025, angular_tolerance=0.1)
            print(validate_stl(f, bed.volume))
            tri = np.frombuffer(f.read_bytes(), dtype, offset=84).copy()
            tri["vertices"][:, :, 1] += offset
            offset += bed.bounding_box().size.Y + 5
            meshes.append(tri)
    faces = np.concatenate(meshes)
    out = dest / "P15-tilt-horn-clamp-31p5.stl"
    out.write_bytes(bytes(80) + len(faces).to_bytes(4, "little") + faces.tobytes())
    read = np.frombuffer(out.read_bytes(), dtype, offset=84)["vertices"]
    p, idx = np.unique(read.reshape(-1, 3), axis=0, return_inverse=True)
    obj = manifold3d.Manifold(manifold3d.Mesh(p, idx.reshape(-1, 3).astype(np.uint32)))
    assert obj.status() == manifold3d.Error.NoError and len(obj.decompose()) == 2
    assert abs(obj.volume() - (ring.volume + bar.volume)) < 0.001 * obj.volume()
    print(out, len(faces), "triangles, two closed solids")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    dest = parser.parse_args().destination
    ring, bar = components()
    verify(ring, bar)
    mesh_pair(ring, bar, dest)
