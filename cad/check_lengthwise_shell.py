"""Read the exported STLs back into robot coordinates and check the fit."""

import argparse
import json
from hashlib import sha256
from itertools import combinations
import numpy as np
import manifold3d as md
from lengthwise_canopy import box, M
import print_lengthwise_shell as D
import check_bridge_fit


def read(name, p, angle):
    raw = (D.OUT / "stl" / (name + ".stl")).read_bytes()
    xyz = np.frombuffer(raw, dtype="3f4,(3,3)f4,u2", offset=84)["f1"]
    points, idx = np.unique(xyz.reshape(-1, 3), axis=0, return_inverse=True)
    m = M(md.Mesh(points, idx.reshape(-1, 3).astype(np.uint32)))
    if name == "front_grille":
        return m.translate(tuple(p.rotate(D.Axis.Y, -90).bounding_box().min)).rotate(
            (0, 90, 0)
        )
    base = tuple(p.rotate(D.Axis.X, angle).bounding_box().min)
    return m.translate(base).rotate((-angle, 0, 0))


def rebuild():
    parts = D.pieces()
    shapes = {}
    for name, (p, angle) in parts.items():
        m = read(name, p, angle)
        assert m.status() == md.Error.NoError and len(m.decompose()) == 1
        assert abs(m.volume() / p.volume - 1) < 0.001
        if name.startswith(("cover", "beam", "fender", "front_grille")):
            shapes[name] = m
        elif name != "insert_trial":
            x = {"front_arm": -32, "rear_arm": -84, "fender": 0}[name]
            shapes[name + "_left"] = m.translate((x, 0, 0))
            shapes[name + "_right"] = m.translate((x, 0, 0)).mirror((0, 1, 0))
    return shapes


def check(shapes, data):
    v, f, c, g = data
    hits = []

    def test(label, a, b):
        overlap = (a ^ b).volume()
        if overlap > 0.01:
            hits.append((label, round(overlap, 3)))

    for (n, a), (k, b) in combinations(shapes.items(), 2):
        test(n + " vs " + k, a, b)
    obstacles = {}
    for i, j in enumerate(np.split(f, np.flatnonzero(np.diff(g)) + 1)[:808]):
        if i in (2, 3):
            continue
        pts = v[j.ravel()]
        lo, hi = pts.min(0), pts.max(0)
        obstacles[str(i)] = (lo, hi)
    for n, (lo, hi) in {
        "Pi plugs": ((-12, 44, 85), (44, 150, 107)),
        "5V lift, slide and plug": ((-186, -42, 5), (21, 42, 37.2)),
        "drive lift and slide": ((-180, -17.1, 44), (33.5, 17.1, 73)),
        "RB USB": ((-127, 16, 102), (-97, 30, 112)),
    }.items():
        obstacles[n] = (np.array(lo), np.array(hi))
    for n, a in shapes.items():
        if n.startswith("beam"):
            continue
        bb = np.array(a.bounding_box())
        for label, (low, high) in obstacles.items():
            if np.all(high > bb[:3] + 0.001) and np.all(low < bb[3:] - 0.001):
                test(n + " vs " + label, a, box(high - low, (low + high) / 2))
    # Look through an aperture enclosing the flush camera lens at neutral.
    far = 300
    frustum = M.hull_points(
        np.array(
            [
                (
                    x,
                    s * (2 + d * np.tan(np.radians(33))),
                    14 + t * (2 + d * np.tan(np.radians(20.5))),
                )
                for x, d in [(-3, 0), (297, far)]
                for s in (-1, 1)
                for t in (-1, 1)
            ]
        )
    )
    # Derive a full yaw guard from the pan assembly and a spherical
    # tilt bound for the modified P15 and camera. Add 3 mm clearance.
    radius = 0
    for i in (215, 216, 217):
        subset = (g == i) if i < 217 else ((g >= 217) & (g < 808))
        p = v[f[subset].ravel()] - [108, 0, 72]
        radius = max(radius, np.linalg.norm(p[:, :2] if i < 217 else p, axis=1).max())
    guard = M.cylinder(100, radius + 3.05, radius + 3.05, 256).translate((108, 0, 22))
    for n, a in shapes.items():
        test(n + " pan bound", a, guard)
    for side, label in [(1, "left"), (-1, "right")]:
        # Park the camera, unplug external leads, remove fender. Move 4 mm
        # forward to pass the bridge uprights, then withdraw laterally.
        cover = shapes["cover_" + label]
        # Raised inner arm ends only touch the flat inner side of the cover.
        for key in ("rear_arm", "front_arm"):
            arm = shapes[key + "_" + label]
            test(
                "forward slide " + key,
                cover,
                M.batch_hull([arm, arm.translate((-4, 0, 0))]),
            )
        fastener = D.cyl(1.5, 16, (64, 56 * side, -11.5))
        import staged_base

        chassis = staged_base.body_parts()["existing_chassis"]
        common = fastener & chassis
        assert common is None or common.volume < 0.001
        for n, a in shapes.items():
            test(
                "grille bolt " + n,
                a,
                M.cylinder(16, 1.5).translate((64, 56 * side, -11.5)),
            )
            if not n.startswith("cover"):
                test(
                    "grille driver " + n,
                    a,
                    M.cylinder(120, 3.5).translate((64, 56 * side, 4)),
                )
        for k, (lo, hi) in obstacles.items():
            if k in ("Pi plugs", "RB USB"):
                continue
            for offset, travel in [
                (np.zeros(3), np.array([4, 0, 0])),
                (np.array([4, 0, 0]), np.array([0, 180 * side, 0])),
            ]:
                low = lo - offset - np.maximum(travel, 0)
                high = hi - offset - np.minimum(travel, 0)
                if high[2] < 61 or low[2] > 159 or high[0] < -145 or low[0] > 58:
                    continue
                test(label + " exit " + k, cover, box(high - low, (low + high) / 2))
        for x, z, face, length, thickness in [
            *(
                (x, 69, 56.5, 10, 5)
                for base in D.STATIONS
                for x in (base - 9, base + 9)
            ),
            *(
                (
                    x,
                    z,
                    119 if z == 76 else 116,
                    12 if z == 76 else 8,
                    6 if z == 76 else 3,
                )
                for x, z in D.mounts()
            ),
        ]:
            shaft = (
                M.cylinder(length, 1.5, 1.5, 36)
                .rotate((-90 * side, 0, 0))
                .translate((x, side * (face + 0.5 - length), z))
            )
            driver = (
                M.cylinder(130, 3.5, 3.5, 36)
                .rotate((-90 * side, 0, 0))
                .translate((x, side * face, z))
            )
            assert 4 <= length - thickness - 0.5 < 7.5
            for k, p in shapes.items():
                if z == 69 and k.startswith(("cover", "fender")):
                    continue
                test(k + " screw " + str((x, z)), shaft, p)
                test(k + " access " + str((x, z)), driver, p)
    for pan in range(-90, 91, 10):
        for tilt in range(-45, 31, 5):
            ray = (
                frustum.rotate((0, tilt, 0))
                .translate((0, 0, 72))
                .rotate((0, 0, pan))
                .translate((108, 0, 0))
            )
            for n, a in shapes.items():
                test(n + " view " + str((pan, tilt)), a, ray)
    assert not hits
    check_bridge_fit.check()
    report = dict(
        camera_poses=304,
        bridge_fasteners=check_bridge_fit.canopy_clearance(shapes),
        guard_radius_mm=round(float(radius + 3.05), 3),
        intersections=hits,
        installed_prints=list(shapes),
        stl_sha256={
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in sorted((D.OUT / "stl").glob("*.stl"))
        },
    )
    (D.OUT / "checks.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Checked", len(shapes), "parts, 304 camera poses, screw access and removal.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh")
    args = parser.parse_args()
    if args.mesh:
        data = tuple(np.load(args.mesh).values())
    else:
        import lengthwise_shell_views as model

        model.assembly()
        data = model.mesh()
    check(rebuild(), data)
