"""Two removable canopy halves on replacement lengthwise frames. Dimensions in mm."""

from pathlib import Path
import json
from build123d import Axis, Plane, Compound, export_step, export_stl, import_step
from lengthwise_batteries import block as box, main_side_support
from shell_s1 import slab
from sensors_s1 import cyl
from export_s0_fit import validate_stl

OUT = Path(__file__).parent / "review" / "canopy"
PILOT = 4.0
STATIONS = (-84, -32)


def limits(x, X, y, Y, z, Z):
    return box((X - x, Y - y, Z - z), ((X + x) / 2, (Y + y) / 2, (Z + z) / 2))


def xy(points, z, h):
    return slab([(x, y, z) for x, y in points], (0, 0, 1), h)


def xz(points, y, d):
    return slab([(x, y, z) for x, z in points], (0, 1, 0), d)


def skin(inner):
    # Intersect three profile prisms to keep the sloping facets planar.
    x, y, z = (-142, 113, 155) if inner else (-145, 116, 158)
    knee = 110 if inner else 111
    p = slab(
        [
            (-160, b, c)
            for b, c in [
                (0, 60 if inner else 62),
                (y, 60 if inner else 62),
                (y, knee),
                (72, z),
                (0, z),
            ]
        ],
        (1, 0, 0),
        240,
    )
    tip, turn = (54.5, 61) if inner else (57.25, 62)
    p &= xy(
        [(x, -1), (tip, -1), (tip, turn), (tip - 0.86 * (120 - turn), 120), (x, 120)],
        40,
        130,
    )
    p &= xz([(x, 50), (70, 50), (70, 165), (x + 34, 165), (x, 111)], -1, 125)
    return p


def shell(left):
    p = skin(False) - skin(True)
    p -= limits(-160, 75, -1, 0.35, 45, 165)
    p -= limits(-151, -125, -1, 83, 55, 79)
    # LiDAR bridge serves as the centre roof. Each half slides sideways.
    p -= limits(-61, 70, 0, 70, 146, 170)
    p -= limits(34, 70, 48, 70, 76, 165)
    p -= limits(48, 70, 50, 71, 84, 165)
    p -= slab(
        [
            (48, y, z)
            for y, z in [(51, 107), (19, 146), (19, 166), (75, 166), (75, 107)]
        ],
        (1, 0, 0),
        22,
    )
    # Recess the shoulders while retaining the diagonal front closure.
    p -= xy([(27, 69), (80, 69), (80, 125), (-12, 125)], 103, 60)
    wall = xy([(23, 70), (27, 70), (-5.2, 116), (-9.2, 116)], 101, 58)
    wall &= skin(False)
    p += wall
    p += limits(23, 30, 70, 72, 102, 158)
    p += limits(-62, 27, 36, 73, 155, 158)
    # Return the face along the outside of the LiDAR pillar.
    p += limits(24, 47, 70, 72.8, 76, 105)
    p += xy([(23, 70), (46, 70), (7, 115), (-8, 115)], 100, 3) & skin(False)
    for x in range(-105, -8, 10):
        p -= (
            box((4.6, 40, 14), (0, 0, 0))
            .rotate(Axis.Z, -17)
            .rotate(Axis.X, -47)
            .translate((x, 94, 134))
        )
    for x in range(-99, -62, 8):
        p -= limits(x - 2, x + 2, 6, 47, 150, 163)
    for z in (87, 94, 101, 108):
        p -= limits(-150, -137, 7, 78, z - 1.7, z + 1.7)
    for z in (97, 105, 113):
        p -= limits(53, 65, 6, 34, z - 2, z + 2)
    if left:
        p -= limits(-17, 70, 69, 122, 83, 117)
    p -= limits(-120, -24, 115.3, 117, 86, 88)
    for x, z in mounts():
        p -= cyl(1.75, 12, (x, 108, z), "y")
    return p if left else p.mirror(Plane.XZ)


def mounts():
    return [(-84, 76), (-84, 103), (-32, 76)]


def frame():
    p = main_side_support(1)
    for x in STATIONS:
        for a in (x - 9, x + 9):
            p -= cyl(PILOT / 2, 8, (a, 44, 69), "y")
    return p


def arm(tall):
    # Broad XZ inner flange against the outside of the longitudinal beam.
    p = limits(-13, 13, 51.5, 56.5, 65, 73) - limits(-4, 4, 51, 57, 71, 74)
    p += limits(-5, 5, 55, 113, 65, 71)
    p += limits(-5, 5, 103, 113, 68, 108 if tall else 81)
    for x in (-9, 9):
        p -= cyl(1.7, 8, (x, 51, 69), "y")
    for z in [76, 103] if tall else [76]:
        p -= cyl(PILOT / 2, 8, (0, 105.5, z), "y")
    return p


def fender():
    # Separate ledge trapped under the two lower shell screws.
    p = limits(-137, -12, 116, 119, 66, 81)
    p += xy([(-137, 118), (-12, 118), (-24, 142), (-125, 142)], 66, 3)
    for x in STATIONS:
        p -= cyl(1.75, 6, (x, 115, 76), "y")
    return p


def grille():
    # A separate front valance allows the two shells to slide past the tracks.
    p = limits(54.5, 57.25, -53, 53, 36, 61)
    for s in (-1, 1):
        # Step over the frame-foot nut, then tuck inside the tilted side view.
        end = slab(
            [
                (54.5, y, z)
                for y, z in [
                    (51.9, 0),
                    (60.1, 0),
                    (60.1, 10),
                    (51, 18),
                    (51, 41),
                    (42, 41),
                    (42, 11),
                    (51.9, 11),
                ]
            ],
            (1, 0, 0),
            2.75,
        )
        end += limits(54.5, 69, 51.9, 60.1, 0, 4)
        end -= cyl(1.7, 6, (64, 56, -1))
        p += end if s == 1 else end.mirror(Plane.XZ)
        for z in (42, 48, 54):
            p -= box((6, 29, 3), (56, s * 22, z))
    return p


def coupon():
    return limits(-9, 9, 0, 12, 0, 10) - cyl(PILOT / 2, 8, (0, 4.5, 5), "y")


def pieces():
    return {
        "cover_left": (shell(True), -90),
        "cover_right": (shell(False), 90),
        "beam_left": (frame(), -90),
        "beam_right": (frame().mirror(Plane.XZ), 90),
        "rear_arm": (arm(True), 0),
        "front_arm": (arm(False), 0),
        "fender_left": (fender(), 0),
        "fender_right": (fender().mirror(Plane.XZ), 0),
        "front_grille": (grille(), 0),
        "insert_trial": (coupon(), 0),
    }


def layout(parts):
    result = {}
    for side, label in [(1, "left"), (-1, "right")]:
        for key in ("cover", "beam", "fender"):
            name = key + "_" + label
            result[name] = parts[name][0]
        for key, x in [("rear_arm", -84), ("front_arm", -32)]:
            p = parts[key][0].translate((x, 0, 0))
            result[key + "_" + label] = p if side == 1 else p.mirror(Plane.XZ)
    result["front_grille"] = parts["front_grille"][0]
    return result


def export(parts):
    report = {}
    for folder in ("stl", "step"):
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    for name, (p, angle) in parts.items():
        assert p.is_valid and len(p.solids()) == 1, (name, len(p.solids()))
        obj = (
            p.rotate(Axis.Y, -90) if name == "front_grille" else p.rotate(Axis.X, angle)
        )
        obj = obj.translate(tuple(-v for v in obj.bounding_box().min))
        size = tuple(round(x, 3) for x in obj.bounding_box().size)
        assert max(size[:2]) <= 210
        step = OUT / "step" / (name + ".step")
        export_step(obj, str(step))
        step.write_text(
            "\n".join(line.rstrip() for line in step.read_text().splitlines()) + "\n"
        )
        back = import_step(str(step))
        assert (
            back.is_valid
            and len(back.solids()) == 1
            and abs(back.volume - p.volume) < 0.01
        )
        file = OUT / "stl" / (name + ".stl")
        export_stl(obj, str(file), tolerance=0.02, angular_tolerance=0.1)
        report[name] = dict(size=size, **validate_stl(file, p.volume))
        print(name, size, flush=True)
    return report


if __name__ == "__main__":
    parts = pieces()
    report = export(parts)
    installed = layout(parts)
    for key, part in installed.items():
        part.label = key
    export_step(
        Compound(children=list(installed.values())), str(OUT / "installed.step")
    )
    (OUT / "parts.json").write_text(json.dumps(report, indent=2) + "\n")
