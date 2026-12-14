"""Faceted enclosure study. All coordinates in the chassis frame, mm."""

import numpy as np
from manifold3d import Manifold as M, CrossSection


def badge(side):
    # Strokes in the side plane, read from outside on either flank.
    strokes = [
        [
            (5, 8),
            (1, 8),
            (0, 7),
            (0, 5),
            (1, 4),
            (4, 4),
            (5, 3),
            (5, 1),
            (4, 0),
            (0, 0),
        ],
        [(0, 0), (0, 8)],
        [(5, 8), (0, 4), (5, 0)],
        [(0, 0), (2.5, 8), (5, 0)],
        [(1, 3), (4, 3)],
        [(0, 8), (0, 0), (5, 0)],
        [(0, 0), (2.5, 8), (5, 0)],
        [(1, 3), (4, 3)],
    ]
    ink = CrossSection()
    for letter, stroke in zip([0, 1, 1, 2, 2, 3, 4, 4], strokes):
        for x, z in stroke:
            ink += CrossSection.circle(0.55, 12).translate((letter * 7 + x, z))
        for a, b in zip(stroke, stroke[1:]):
            ink += CrossSection.hull_points(
                [
                    (letter * 7 + x + dx, z + dz)
                    for x, z in (a, b)
                    for dx, dz in (
                        (-0.55, -0.25),
                        (0.55, 0.25),
                        (-0.25, 0.55),
                        (0.25, -0.55),
                    )
                ]
            )
    return (
        M.extrude(ink, 0.5)
        .rotate((90, 0, 180 if side > 0 else 0))
        .translate((-61 + side * 16, 116 * side, 88))
    )


def box(size, at):
    return M.cube(size, True).translate(at)


def hull(rows):
    return M.hull_points(
        np.array(
            [(x, s * y, z) for a, b, y, z in rows for x in (a, b) for s in (-1, 1)],
            float,
        )
    )


def canopy():
    # Chamfered lower edge, tall side walls, sloping shoulders and swept tail.
    outer = hull(
        [
            (-139, 64, 108, 60),
            (-145, 67, 116, 68),
            (-145, 67, 116, 113),
            (-117, 67, 73, 158),
        ]
    )
    inner = hull(
        [
            (-137, 61, 106, 59),
            (-142, 64, 113, 69),
            (-142, 64, 113, 112),
            (-115, 64, 72, 155),
        ]
    )
    shell = outer - inner
    # Both packs clear the opening, including the upper case during lifting.
    shell -= box((65, 166, 90), (-136, 0, 34))
    # Left access and LiDAR bridge pillars.
    shell -= box((66, 30, 34), (16, 115, 101))
    for x, y in ((36, 28), (36, -28), (-34, 20), (-34, -20)):
        shell -= M.cylinder(12, 5, 5, 32).translate((x, y, 151))
    for x in range(-99, -57, 8):
        shell -= box((4, 78, 12), (x, 0, 157))
    for z in range(88, 113, 7):
        for y in (-45, 45):
            shell -= box((20, 76, 3.4), (-145, y, z))
    for s in (-1, 1):
        # Through slots follow the shoulder pitch.
        for x in range(-107, 52, 10):
            cut = (
                box((4.6, 40, 15), (0, 0, 0))
                .rotate((0, 0, -s * 17))
                .rotate((-s * 46, 0, 0))
            )
            shell -= cut.translate((x, s * 94, 135))
        for z in (123, 132, 141):
            shell -= box((12, 40, 4), (66, s * 46, z))
    yield "shell", shell
    # Inboard apron stays behind the camera base. Return cheeks frame the open recess.
    yield "body", box((2.4, 150, 64), (69.6, 0, 32))
    yield "body", box((4.5, 150, 5), (66.15, 0, 61.5))
    yield "body", hull([(100, 127, 65, -7), (100, 134, 74, -3), (100, 134, 74, 0)])
    for s in (-1, 1):
        cheek = hull(
            [(67, 76, 19, 61), (67, 81, 25, 68), (67, 81, 25, 82), (67, 68, 23, 113)]
        ).translate((0, s * 80, 0))
        yield "body", cheek
        yield (
            "body",
            hull(
                [(-136, 58, 12, 65), (-140, 63, 14, 68), (-130, 54, 10, 72)]
            ).translate((0, s * 127, 0)),
        )
        yield "red", badge(s)
        yield (
            "fastener",
            M.cylinder(1.6, 3.5, 3.5, 32)
            .rotate((0, 90, 0))
            .translate((81, s * 95, 74)),
        )
        for x in (-84, 36):
            yield "body", box((12, 61.5, 8), (x, s * 82.25, 70))
            yield (
                "fastener",
                M.cylinder(1.6, 3.5, 3.5, 32)
                .rotate((-90 * s, 0, 0))
                .translate((x, s * 116, 72)),
            )
        yield "red", box((116, 0.5, 1.7), (-73, s * 116.25, 83))
        for y in (60, 67):
            yield (
                "red",
                box((0.5, 4, 12), (0, 0, 0))
                .rotate((s * 30, 0, 0))
                .translate((71.05, s * y, 19)),
            )


def enclose(data):
    v, f, c, g = data
    # Replace the temporary flat panels and arms only.
    assert g.max() == 813 and np.allclose(v[f[g == 173]].min((0, 1)), [-12, -42.5, 100])
    keep = g < 808
    f, c, g = f[keep], c[keep], g[keep]
    v = v[: f.max() + 1]
    keys = {"shell": 814, "red": 815, "body": 816, "fastener": 817}
    # Check the enclosure against conservative bounds for each retained mesh.
    groups = np.split(f, np.flatnonzero(np.diff(g)) + 1)
    bounds = []
    for group in groups:
        p = v[group.ravel()]
        bounds.append((p.min(0), p.max(0)))
    # Enclose lift and extraction plus straight plug corridors from lengthwise_batteries.
    bounds.extend(
        [
            (np.array([-186, -42, 5]), np.array([21, 42, 37.2])),
            (np.array([-180, -17.1, 44]), np.array([33.5, 17.1, 73])),
        ]
    )
    for name, part in canopy():
        assert part.volume() > 0
        b = np.array(part.bounding_box())
        for index, (lo, hi) in enumerate(bounds):
            if np.all(hi > b[:3] + 0.001) and np.all(lo < b[3:] - 0.001):
                common = part ^ box(hi - lo, (hi + lo) / 2)
                assert common.volume() < 0.001, (name, index, common.volume())
        mesh = part.to_mesh()
        faces = mesh.tri_verts.astype(np.int32)
        f = np.concatenate((f, faces + len(v)))
        v = np.concatenate((v, mesh.vert_properties[:, :3]))
        c = np.concatenate((c, np.zeros((len(faces), 3))))
        g = np.concatenate((g, np.full(len(faces), keys[name], dtype=np.int32)))
    return v, f, c, g
