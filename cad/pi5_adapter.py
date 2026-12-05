"""Pi 5 centered-board adapter R2; retain the main deck and U1 parts.

Run: .venv/bin/python cad/pi5_adapter.py
Coordinates in mm, robot X forward, Y left. No cooler or USB-device fit claim.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import manifold3d as manifold

from build123d import (Align, Axis, Box, Compound, Cylinder, export_step,
                      export_stl, fillet)
import upper_s1 as U
import sensors_s1 as S
from export_s0_fit import validate_stl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'cad/review/pi5-r2'
# Hole pattern remains 49 x 58, but its centre moves 10 mm away from USB.
BOARD = [(x, y) for x in (-8.5, 40.5) for y in (-39, 19)]
# Existing deck grid holes, clear of both LiDAR feet and OpenCR adapter.
BASE = [(x, y) for x in (-8, 16) for y in (-48, 48)]


def plate():
    p = Box(64, 96, 3, align=(Align.CENTER, Align.CENTER, Align.MIN))
    p = fillet(p.edges().filter_by(Axis.Z), 4)
    for x in (-24, 0):
        for y in (-54, 54):
            tab = Box(12, 20, 3, align=(Align.CENTER, Align.CENTER, Align.MIN))
            tab = fillet(tab.edges().filter_by(Axis.Z), 3)
            p += tab.translate((x, y, 0))
    for points, radius in ((BOARD, 1.35), (BASE, 1.7)):
        for x, y in points:
            p -= U.cylinder(radius, 5, (x - 16, y, -1))
    window = Box(34, 50, 5)
    window = fillet(window.edges().filter_by(Axis.Z), 5)
    p -= window.translate((0, 0, 1.5))
    return p


def intersection(a, b):
    hit = a & b
    return abs(hit.volume) if hit is not None else 0


def exported_holes(stl):
    """Count and locate openings in a mid-plane section of the delivered mesh."""
    raw = stl.read_bytes()
    count = int.from_bytes(raw[80:84], 'little')
    dtype = np.dtype([('normal','<f4',3), ('vertices','<f4',(3,3)), ('attribute','<u2')])
    vertices = np.frombuffer(raw,dtype=dtype,offset=84,count=count)['vertices']
    points, indices = np.unique(vertices.reshape(-1,3),axis=0,return_inverse=True)
    solid = manifold.Manifold(manifold.Mesh(points,indices.reshape(-1,3).astype(np.uint32)))
    loops = solid.slice(1.5).to_polygons()
    openings = []
    for loop in loops:
        q = np.asarray(loop)
        area = abs(float(np.sum(q[:,0]*np.roll(q[:,1],-1)-q[:,1]*np.roll(q[:,0],-1))/2))
        if area < 20:
            openings.append(dict(area_mm2=area, centre_mm=((q.min(axis=0)+q.max(axis=0))/2).tolist()))
    # Eight fastener openings, central window, and outer boundary.
    if len(loops) != 10 or len(openings) != 8:
        raise ValueError(f'Exported mesh has {len(openings)} small holes and {len(loops)} section loops')
    expected = [(x+16,y+64,r) for holes,r in ((BOARD,1.35),(BASE,1.7)) for x,y in holes]
    for x,y,r in expected:
        matches = [o for o in openings if np.linalg.norm(np.array(o['centre_mm'])-[x,y]) < .025]
        if len(matches) != 1 or abs(matches[0]['area_mm2']-np.pi*r*r) > .05:
            raise ValueError(f'Missing or wrong-size exported hole at {x,y}')
    return openings


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = plate()
    installed = p.translate((16, 0, 76))
    board = Box(56, 85, 1.6, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((16, 0, 85))
    for xy in BOARD:
        board -= U.cylinder(1.35, 4, (*xy, 84))
    retained = U.installed()
    deck = retained['deck']
    # Use actual sensor assembly parts for collision checks, not a guessed mirror.
    sensor_parts = S.sensor_static()
    # HAT and its existing supports follow the relocated board. This is only
    # an envelope; Pi 5 cooler/HAT seating has not been qualified.
    sensor_parts = {n: (s.translate((0, -10, 0)) if 'hat' in n else s)
                    for n, s in sensor_parts.items()}
    checks = {}
    def check(name, condition):
        checks[name] = bool(condition)
    check('single_valid_solid', p.is_valid and len(p.solids()) == 1)
    check('board_centered', abs(board.bounding_box().center().Y) < 1e-6)
    check('board_centered_x', abs(board.bounding_box().center().X-installed.bounding_box().center().X) < 1e-6)
    check('board_centered_y_on_plate', abs(board.bounding_box().center().Y-installed.bounding_box().center().Y) < 1e-6)
    check('usb_edge_moves_inward_10mm', abs(U.pi_pcb().bounding_box().max.Y - board.bounding_box().max.Y - 10) < 1e-6)
    check('old_usb_side_fasteners_obstructed', all(intersection(U.pi_pcb(), U.cylinder(3, 50, (x, 40, 79))) > 1 for x in (-8, 40)))
    hardware = {}
    for i, xy in enumerate(BASE):
        check(f'deck_hole_{i}', intersection(deck, U.cylinder(1.5, 6, (*xy, 59))) < 1e-6)
        landing = U.ring(7, 3.4, .2, (*xy, 63.8))
        check(f'deck_washer_support_{i}', abs(intersection(deck, landing) - landing.volume) < 1e-5)
        tool = U.cylinder(3, 48, (*xy, 79))
        check(f'board_tool_access_{i}', intersection(board, tool) < 1e-6)
        # Both rows are inward of the rejected +/-56 row. Do not rely only
        # on bore absence: a missing deck would also have zero intersection.
        check(f'base_inside_inset_rows_{i}', abs(xy[1])+3.5 <= 52)
        column = U.standoff(12, xy, 64)
        hardware[f'column_{i}'] = column
        for name, shape in sensor_parts.items():
            check(f'column_{i}_clear_{name}', intersection(column, shape) < 1e-5)
            check(f'tool_{i}_clear_{name}', intersection(tool, shape) < 1e-5)
        washer = U.ring(7, 3.4, .2, (*xy, 78.8))
        check(f'adapter_washer_support_{i}', abs(intersection(installed, washer) - washer.volume) < 1e-5)
    for i, xy in enumerate(BOARD):
        spacer = U.ring(5, 2.7, 6, (*xy, 79))
        hardware[f'board_spacer_{i}'] = spacer
        land = U.ring(5, 2.7, .2, (*xy, 78.8))
        check(f'board_spacer_support_{i}', abs(intersection(installed, land) - land.volume) < 1e-5)
    check('opencr_adapter_clear', intersection(installed, retained['opencr_adapter']) < 1e-5)
    for name, shape in sensor_parts.items():
        check(f'adapter_clear_{name}', intersection(installed, shape) < 1e-5)
    failures = [name for name, passed in checks.items() if not passed]
    if failures:
        raise ValueError(failures)
    bb = p.bounding_box()
    printable = p.translate((-bb.min.X, -bb.min.Y, -bb.min.Z))
    stl = OUT / 'pi5_adapter_centered_r2.stl'
    export_stl(printable, str(stl), tolerance=.025, angular_tolerance=.1)
    export_step(printable, str(OUT / 'pi5_adapter_centered_r2.step'))
    mesh = validate_stl(stl, printable.volume)
    holes = exported_holes(stl)
    scene = {'adapter': installed, 'pi5_pcb_envelope': board, 'deck': deck,
             'opencr_adapter': retained['opencr_adapter'], **hardware, **sensor_parts}
    for name, shape in scene.items():
        shape.label = name
    export_step(Compound(children=list(scene.values())), str(OUT / 'installed.step'))
    receipt = dict(revision='R2', checks=checks, failures=failures, mesh=mesh,
                   exported_small_holes=holes, exported_small_hole_count=len(holes),
                   pcb_edge_to_base_hole_centre_mm=5.5,
                   pcb_edge_to_6mm_tool_envelope_mm=2.5,
                   source_sha256={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                                  for path in (Path(__file__), ROOT/'cad/upper_s1.py', ROOT/'cad/sensors_s1.py', ROOT/'cad/out/step/deck_p0.step')},
                   board_holes_robot_mm=BOARD, deck_holes_robot_mm=BASE,
                   size_mm=list(printable.bounding_box().size),
                   stl_sha256=hashlib.sha256(stl.read_bytes()).hexdigest(),
                   limits='PCB envelope and retained CAD only. USB devices, cooler, HAT, shell, strength and physical fit unqualified.')
    (OUT / 'validation.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
