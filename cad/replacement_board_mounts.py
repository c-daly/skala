"""Printable OpenRB-150 and Adafruit 4754 mounts for Skala's retained deck.

Run .venv/bin/python cad/replacement_board_mounts.py from the repository.
All XY coordinates are in the robot frame (mm), X forward, Y left.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import manifold3d
import numpy as np
from build123d import Align, Axis, Box, Plane, Polygon, export_step, export_stl, extrude, fillet, import_step

import lidar_carrier_forward20 as lidar
import pi5_adapter as pi5
import sensors_s1 as sensors
import shell_s1
import upper_s1 as upper
from export_s0_fit import validate_stl

HERE = Path(__file__).resolve().parent
OUT = HERE / "review/openrb-bno085"
PLATE_Z = upper.ADAPTER_BOTTOM
BOARD_BORE = 2.4  # M2 clearance through the plate and integral insulating bosses
DECK_BORE = 3.4   # M3 into the retained 12 mm columns


@dataclass(frozen=True)
class Mount:
    name: str
    center: tuple
    plate_size: tuple
    pcb_size: tuple
    pitch: tuple
    column_xy: tuple
    window: tuple
    boss_height: float

    @property
    def board_z(self):
        return PLATE_Z + self.plate_size[2] + self.boss_height

    @property
    def board_holes(self):
        x, y = self.center
        return [(x + i * self.pitch[0] / 2, y + j * self.pitch[1] / 2)
                for i in (-1, 1) for j in (-1, 1)]


OPENRB = Mount("openrb150_mount", (-64, 23), (90, 30, 4), (66, 25, 1.6),
               (61.5, 20.5), ((-104, 32), (-24, 32)), (48, 15), 9)
# The IMU's two STEMMA sockets face +/-Y. Move one P9 column 40 mm rearward.
IMU = Mount("bno085_mount", (-84, -32), (50, 30, 3), (22.86, 25.4, 1.57),
            (17.78, 20.32), ((-104, -32), (-64, -32)), (10, 14), 5)


def rounded_box(size, center, bottom, radius):
    block = Box(*size, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return fillet(block.edges().filter_by(Axis.Z), radius).translate((*center, bottom))


def installed_mount(spec):
    thickness = spec.plate_size[2]
    part = rounded_box(spec.plate_size, spec.center, PLATE_Z, 4)
    part -= rounded_box((*spec.window, thickness + 2), spec.center, PLATE_Z - 1, 2)
    if spec == IMU:
        arrow = Polygon((12, 4), (16, 6), (12, 8), align=None)
        part -= extrude(arrow, amount=1).translate((*spec.center, PLATE_Z + thickness - 0.6))
    for xy in spec.column_xy:
        part -= upper.cylinder(DECK_BORE / 2, thickness + 2, (*xy, PLATE_Z - 1))
    for xy in spec.board_holes:
        part += upper.cylinder(2.3, spec.boss_height, (*xy, PLATE_Z + thickness))
        part -= upper.cylinder(BOARD_BORE / 2, thickness + spec.boss_height + 2,
                               (*xy, PLATE_Z - 1))
    return part


def stl_sections(path, spec, origin):
    """Measure the delivered mesh at both faces of each functional bore."""
    dtype = np.dtype([("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attr", "<u2")])
    triangles = np.frombuffer(path.read_bytes(), dtype=dtype, offset=84)["vertices"]
    vertices, indices = np.unique(triangles.reshape(-1, 3), axis=0, return_inverse=True)
    mesh = manifold3d.Manifold(manifold3d.Mesh(vertices, indices.reshape(-1, 3).astype("uint32")))
    samples = {}
    thickness = spec.plate_size[2]
    for z in (0.2, thickness - 0.2, thickness + spec.boss_height - 0.2):
        loops = mesh.slice(z).to_polygons()
        # Clockwise loops are interiors. The window and engraved arrow are
        # larger than either fastener bore.
        holes = []
        for loop in loops:
            size = np.ptp(loop, axis=0)
            area2 = np.sum(loop[:, 0] * np.roll(loop[:, 1], -1) - loop[:, 1] * np.roll(loop[:, 0], -1))
            if area2 < 0 and max(size) < DECK_BORE + 0.25:
                xy = (loop.max(axis=0) + loop.min(axis=0)) / 2 + origin[:2]
                holes.append((xy, size))
        expected = [(xy, BOARD_BORE) for xy in spec.board_holes]
        if z < thickness:
            expected.extend((xy, DECK_BORE) for xy in spec.column_xy)
        if len(expected) != len(holes) or any(
            not any(np.max(np.abs(point - xy)) < 0.025 and np.max(np.abs(size - diameter)) < 0.025
                    for point, size in holes) for xy, diameter in expected
        ):
            raise ValueError(f"{path.name}: fastener holes differ at Z={z}")
        samples[z] = len(holes)
    return samples


def assembly_checks(parts):
    deck = import_step(str(HERE / "out/step/deck_p0.step")).translate((-28, 0, upper.DECK_BOTTOM))
    side = sensors.bridge_side()
    neighbors = {
        "pi5_r2": pi5.plate().translate((16, 0, PLATE_Z)),
        "pi5_board": sensors.box((56, 85, 1.6), (16, 0, 85.8)),
        "lidar_left": side, "lidar_right": side.mirror(Plane.XZ),
        "lidar_carrier_forward20": lidar.carrier(),
        "lidar_bridge_forward20": lidar.revised(sensors.lidar_bridge(), 134, 4),
        **shell_s1.installed(),
    }
    # Screwdriver / plug paths are reserved volumes, not vendor cable models.
    service = {
        "usb_c_rear_30x14x9": sensors.box((30, 14, 9), (-112, 23, OPENRB.board_z + 3)),
        "terminal_front_15x14x11": sensors.box((15, 14, 11), (-23.5, 23, OPENRB.board_z + 5)),
        "dxl_vertical_18x25x19": sensors.box((18, 25, 19), (-78, 23, OPENRB.board_z + 12)),
    }
    for sign in (-1, 1):
        service[f"qt_{sign}_18x8x6"] = sensors.box((8, 18, 6), (-84, -32 + sign * (12.7 + 9), IMU.board_z + 3))
    checks = []

    def check(name, result):
        if not result:
            raise ValueError(name)
        checks.append(name)

    def clear(name, item, obstacles):
        for label, obstacle in obstacles.items():
            check(f"{name} clears {label}", pi5.intersection(item, obstacle) < 1e-5)

    boards = {spec.name: rounded_box(spec.pcb_size, spec.center, spec.board_z, 2)
              for spec in parts}
    hardware = {}
    for spec, part in parts.items():
        check(f"{spec.name} single solid", part.is_valid and len(part.solids()) == 1)
        clear(spec.name, part, neighbors)
        clear(f"{spec.name} PCB", boards[spec.name], neighbors)
        for xy in spec.column_xy:
            hole = upper.cylinder(1.5, 6, (*xy, upper.DECK_BOTTOM - 1))
            check(f"deck bore {xy}", pi5.intersection(deck, hole) < 1e-6)
            for surface, z, label in ((deck, upper.DECK_TOP, "deck"),
                                      (part, PLATE_Z + spec.plate_size[2], "mount")):
                washer = upper.ring(7, 3.4, 0.2, (*xy, z - 0.2))
                check(f"{label} supports washer {xy}",
                      abs(pi5.intersection(surface, washer) - washer.volume) < 1e-5)
            column = upper.standoff(12, xy, upper.DECK_TOP)
            clear(f"column {xy}", column, neighbors)
            hardware[f"M3 head and washer {xy}"] = upper.cylinder(3.5, 3.5, (*xy, PLATE_Z + spec.plate_size[2]))
            tool = upper.cylinder(3.5, 26, (*xy, PLATE_Z + spec.plate_size[2]))
            clear(f"column driver {xy}", tool, {**boards, **neighbors})
        # Nuts fit under the removable plate, above the deck. The PCB is an
        # unperforated envelope here, so these checks use the actual boss bores.
        for xy in spec.board_holes:
            bore = upper.cylinder(1, spec.board_z - PLATE_Z + 2, (*xy, PLATE_Z - 1))
            check(f"M2 shank {xy}", pi5.intersection(part, bore) < 1e-6)
            tool = upper.cylinder(3.0, 7, (*xy, PLATE_Z - 7))
            clear(f"nut access {xy}", tool, {str(c): upper.standoff(12, c, upper.DECK_TOP)
                                              for c in spec.column_xy})
            hardware[f"M2 head {xy}"] = upper.cylinder(2, 2, (*xy, spec.board_z + spec.pcb_size[2]))
    clear("two plates", parts[OPENRB], {IMU.name: parts[IMU]})
    for name, path in service.items():
        clear(name, path, {**neighbors, **hardware, **{s.name: p for s, p in parts.items()}})
    return checks


def export_checked(parts, directory):
    records = {}
    for spec, part in parts.items():
        origin = (spec.center[0] - spec.plate_size[0] / 2,
                  spec.center[1] - spec.plate_size[1] / 2, PLATE_Z)
        printable = part.translate(tuple(-v for v in origin))
        stl = directory / (spec.name + ".stl")
        export_stl(printable, str(stl), tolerance=0.02, angular_tolerance=0.08)
        export_step(printable, str(directory / (spec.name + ".step")))
        records[spec.name] = {
            **validate_stl(stl, printable.volume), "size_mm": list(printable.bounding_box().size),
            "stl_origin_on_robot_mm": origin, "column_xy_mm": spec.column_xy,
            "pcb_holes_xy_mm": spec.board_holes, "pcb_underside_z_mm": spec.board_z,
            "mesh_bore_counts_by_height_mm": stl_sections(stl, spec, origin),
            "stl_sha256": hashlib.sha256(stl.read_bytes()).hexdigest(),
        }
    return records


def main():
    parts = {spec: installed_mount(spec) for spec in (OPENRB, IMU)}
    checks = assembly_checks(parts)
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as staging:
        directory = Path(staging)
        records = export_checked(parts, directory)
        (directory / "validation.json").write_text(json.dumps({"parts": records, "assembly_checks": checks}, indent=2) + "\n")
        for path in directory.iterdir():
            path.replace(OUT / path.name)
    print(f"{len(parts)} mounts exported; {len(checks)} assembly checks passed.")


if __name__ == "__main__":
    main()
