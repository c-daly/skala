"""Check the printed P6 / P11 / forward20 P12 interfaces on the raised deck.

Run .venv/bin/python cad/check_bridge_fit.py. Dimensions refer to the exported
meshes in mm. Print accuracy, load capacity and actual hardware remain bench checks.
"""
from pathlib import Path

import manifold3d as md
import numpy as np

import sensors_s1 as sensors
from lengthwise_batteries import MAIN_UNDERSIDE, TOP_X


HERE = Path(__file__).resolve().parent
PRINTS = HERE / "out/stl"
REVIEW = HERE / "review"
Z = MAIN_UNDERSIDE


def mesh(path):
    raw = path.read_bytes()
    count = int.from_bytes(raw[80:84], "little")
    if len(raw) != 84 + count * 50:
        raise ValueError(f"Invalid binary STL length for {path}")
    vertices = np.frombuffer(raw, dtype="3f4,(3,3)f4,u2", offset=84)["f1"]
    points, index = np.unique(vertices.reshape(-1, 3), axis=0, return_inverse=True)
    body = md.Manifold(md.Mesh(points, index.reshape(-1, 3).astype(np.uint32)))
    if body.status() != md.Error.NoError or len(body.decompose()) != 1 or body.volume() <= 0:
        raise ValueError(f"Invalid solid in {path}")
    return body


def holes(part, z):
    """Read the centres of the Ø3.4 holes at this height, to 0.01 mm."""
    result = set()
    for loop in part.slice(z).to_polygons():
        if np.max(np.abs(np.ptp(loop, axis=0) - 3.4)) < 0.01:
            result.add(tuple(np.round((loop.min(0) + loop.max(0)) / 2, 2)))
    return result


def cylinder(xy, z, radius, height):
    return md.Manifold.cylinder(height, radius, radius, 96).translate((*xy, z))


def clear(label, part, obstacles):
    for name, other in obstacles.items():
        if (part ^ other).volume() > 0.0001:
            raise ValueError(f"{label} intersects {name}")


def hardware(xy, up, canopy=False):
    """Conservative solid envelopes. Only the rear P12 pair is under the roof lip."""
    base = Z if up else Z + 68
    thin = canopy and not up and xy[0] < 0
    head = base - 3.5 if up else base + 10.5
    shaft = base - 0.5 if up else base - 5.5
    nut = base + 10 if up else base - 4.5
    return {
        "M3 shank": cylinder(xy, shaft, 1.5, 16),
        "head": cylinder(xy, head, 3, 0.8) if thin else cylinder(xy, head, 2.75, 3),
        "washer": cylinder(xy, base - 0.5 if up else base + 10, 3.5, 0.5),
        "washer and nyloc": cylinder(xy, nut, 3.5, 4.5),
    }


def joint(xy, rail, plate, up, obstacles):
    # Both joints comprise a 4 mm plate and a 6 mm rail. The screw head
    # sits against the plate, underneath for P6 and on top for P12.
    plate_z, rail_z = (Z, Z + 4) if up else (Z + 74, Z + 68)
    for part, z, thickness in ((plate, plate_z, 4), (rail, rail_z, 6)):
        for height in (z, z + thickness - 0.2):
            seat = cylinder(xy, height, 3.5, 0.2) - cylinder(xy, height, 1.71, 0.2)
            if abs((seat ^ part).volume() - seat.volume()) > 0.0001:
                raise ValueError(f"Incomplete Ø7 bearing surface at {xy}, Z={height}")
    for name, part in hardware(xy, up).items():
        clear(f"{name} at {xy}", part, obstacles)
    if not up and xy[0] < 0:
        clear(f"Low head at {xy}", hardware(xy, up, canopy=True)["head"], obstacles)


def canopy_clearance(shapes):
    """Sweep each convex fastener envelope relative to the two moving covers."""
    gaps = {}
    for side, label in ((1, "left"), (-1, "right")):
        cover = shapes[f"cover_{label}"]
        for up, positions in ((True, sensors.BRIDGE_FEET), (False, sensors.BRIDGE_TOP)):
            for xy in positions:
                if xy[1] * side < 0:
                    continue
                for name, part in hardware(xy, up, canopy=True).items():
                    clear(f"{name} at {xy}", part, shapes)
                    aft = part.translate((-4, 0, 0))
                    inward = aft.translate((0, -180 * side, 0))
                    for a, b in ((part, aft), (aft, inward)):
                        sweep = md.Manifold.batch_hull([a, b])
                        clear(f"Cover removal past {name} at {xy}", sweep, {label: cover})
                        if name == "head" and not up and xy[0] < 0:
                            gap = sweep.min_gap(cover, 10)
                            gaps[label] = min(gap, gaps.get(label, gap))
    if len(gaps) != 2 or min(gaps.values()) < 0.699:
        raise ValueError(f"Check rear P12 head clearance against the instructions: {gaps}")
    return {
        "rear_P12_head_diameter_mm": 6,
        "rear_P12_head_height_mm": 0.8,
        "washer_thickness_mm": 0.5,
        "min_rear_head_gap_during_removal_mm": {k: round(v, 3) for k, v in gaps.items()},
    }


def check_pi_entry(frames):
    """Confirm the R2 plate clears both P11 frames on the side-entry path."""
    pi = mesh(REVIEW / "pi5-r2/pi5_adapter_centered_r2.stl").translate((-16, -64, Z + 16))
    # Across the robot at X=8, 4 mm clear of the 12 mm standoffs. The whole
    # width of the plate fits between the uprights with 4 mm to spare at each end.
    across = md.Manifold.cube((64, 400, 3)).translate((-24, -200, Z + 20))
    clear("R2 side entry", across, frames)
    # Forward 8 mm, then down 4 mm. Between 1 mm samples the part cannot
    # approach either frame by more than 0.5 mm from the nearer sample.
    moves = [(x, 0, 4) for x in range(-8, 1)] + [(0, 0, z) for z in range(3, -1, -1)]
    for delta in moves:
        if any(pi.translate(delta).min_gap(frame, 1) <= 0.5 for frame in frames.values()):
            raise ValueError(f"R2 lacks clearance near {delta}")


def check():
    deck = mesh(PRINTS / "deck_p0.stl").translate((-28, 0, Z))
    plate = mesh(REVIEW / "lidar-carrier-forward20/lidar_bridge_forward20.stl")
    plate = plate.translate((-54, -68, Z + 74))
    if deck.bounding_box() != (-110, -60, Z, 54, 60, Z + 4):
        raise ValueError("Expected the 164 × 120 × 4 mm P6 deck")
    feet, tops = set(sensors.BRIDGE_FEET), set(sensors.BRIDGE_TOP)
    if feet != {(x, y) for x in (40, -32) for y in (56, -56)}:
        raise ValueError("P11 foot pattern no longer matches rows 2 and 11 of P6")
    if tops != {(x, y) for x in (36, -20) for y in (64, -64)}:
        raise ValueError("P11 top pattern no longer matches the 128 × 56 mm layout")
    deck_holes = holes(deck, Z + 2)
    if not feet <= deck_holes or not tops <= holes(plate, Z + 76):
        raise ValueError("Missing bridge fixing holes in P6 or P12")
    frames = {}
    for side, label in ((1, "left"), (-1, "right")):
        # Undo each print's bed rotation, preserving its handedness.
        frame = mesh(PRINTS / f"lidar_side_frame_s1_{label[0].upper()}.stl")
        frame = frame.rotate((side * 90, 0, 0)).translate((-40, 68 * side, Z + (4 if side > 0 else 74)))
        frames[label] = frame
        for z, expected in ((Z + 7, feet), (Z + 71, tops)):
            if holes(frame, z) != {p for p in expected if p[1] * side > 0}:
                raise ValueError(f"Wrong {label} P11 hole pattern at Z={z}")
        clear(label, frame, {"P6": deck, "P12": plate})
        obstacles = {"P6": deck, "P11": frame, "P12": plate}
        for folder, prefix in (("lengthwise-batteries", "deck_frame"), ("canopy", "beam")):
            support = mesh(REVIEW / folder / "stl" / f"{prefix}_{label}.stl")
            support = support.rotate((side * 90, 0, 0)).translate((-102, side * 51.5, 0 if side > 0 else Z))
            fixings = {(x, 40 * side) for x in TOP_X}
            if holes(support, Z - 5) != fixings or not fixings <= deck_holes:
                raise ValueError(f"Wrong {label} {prefix} fixings under P6")
            obstacles[prefix] = support
        arm = mesh(REVIEW / "canopy/stl/front_arm.stl").translate((-45, 51.5, 65))
        obstacles["canopy arm"] = arm if side > 0 else arm.mirror((0, 1, 0))
        for xy in feet:
            if xy[1] * side > 0:
                joint(xy, frame, deck, True, obstacles)
        for xy in tops:
            if xy[1] * side > 0:
                joint(xy, frame, plate, False, obstacles)
    check_pi_entry(frames)
    return deck, frames, plate


if __name__ == "__main__":
    check()
    print("P6 feet 112 × 72, P12 rails 128 × 56. All eight M3×16 joints and Ø7 seats clear.")
    print("P6 fits both lower frame pairs. P11 screws clear the front arms. R2 enters from either side.")
