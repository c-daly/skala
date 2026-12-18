"""Skala open-frame fit trial for Adafruit 5625. All lengths are mm.

Run .venv/bin/python cad/qt_hub_5625.py from the checkout. The plate prints
back down. Local X is forward, Y up the post and Z outboard on the right.
Board source: Adafruit Stemma QT 5 Port Hub.brd, blob 830576527b5a8f7ba3b78ccbac4e377bd63b9847.
See cad/review/qt-hub-5625/README.md for hardware and limits.
"""
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

from build123d import (Align, Axis, Box, Color, Compound, Cylinder, Plane,
                      RegularPolygon, export_step, export_stl, extrude, fillet,
                      import_step)

import sensors_s1
from export_s0_fit import validate_stl

OUT = Path(__file__).resolve().parent / "review" / "qt-hub-5625"
NAME = "skala_qt_5625"
PCB = (25.4, 17.78, 1.6)  # assumed stack thickness
HOLES = list(product((-10.16, 10.16), (-6.35, 6.35)))
PORTS = [i * 5.08 for i in range(-2, 3)]
TIES = (20, 46)
SLOTS = list(product((-6.5, 6.5), TIES))
BASE, SEAT = 4, 9
BORE_D, NUT_AF, POCKET = 2.35, 4.4, 3.3
P11_X, FACE, HUB_Z = 48, -68, 84
DECK_LIFT = 15  # lengthwise-batteries, underside 75 instead of 60


def require(value, message):
    if not value:
        raise ValueError(message)


def pad(size, center, corner=0):
    b = Box(*size)
    if corner:
        b = fillet(b.edges().filter_by(Axis.Z), corner)
    return b.translate(center)


def pin(d, height, x, y, z):
    return Cylinder(d / 2, height, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((x,y,z))


def hexagon(af, height, x, y, z):
    return extrude(RegularPolygon(af / math.sqrt(3), 6), amount=height).translate((x,y,z))


def plate():
    p = pad((34, 26, BASE), (0, 0, BASE / 2), 4)
    p += pad((22, 48, BASE), (0, 28, BASE / 2), 3)
    # Round both inside shoulders where the strap tongue meets the wider base.
    shoulders = [e for e in p.edges().filter_by(Axis.Z) if abs(e.center().Y-13)<.01
                 and abs(abs(e.center().X)-11)<.01]
    p = fillet(shoulders, 1.8)
    for x, y in SLOTS:
        p -= pad((3.2, 4, BASE+2), (x, y, BASE/2), .8)
    for x, y in HOLES:
        p += pin(5, SEAT-BASE, x, y, BASE)
        p -= hexagon(NUT_AF, POCKET+1, x, y, -1)
        p -= pin(BORE_D, SEAT+2, x, y, -1)
    return p


def board():
    b = pad(PCB, (0, 0, SEAT+PCB[2]/2), 2.54)
    for x, y in HOLES:
        b -= pin(2.5, 3, x, y, SEAT-.5)
    return b


def hardware(x, y):
    # M2 x 10, pan head, thin insulating washer, plain nut.
    under_head = SEAT+PCB[2]+.5
    tip = under_head - 10
    require(0.4 <= tip <= POCKET-1.6-.4, "Check nut engagement and tip")
    shank = pin(2,10,x,y,tip)
    return (shank + pin(4,1.6,x,y,under_head) + pin(4.5,.5,x,y,under_head-.5)
            + hexagon(4,1.6,x,y,POCKET-1.6))


def place(p):
    return p.rotate(Axis.X,90).translate((P11_X,FACE,HUB_Z))


def example_routes():
    """Routed estimating strings from the v2 drawings, not surveyed cables.

    Each starts at an assumed board connector and ends on the outer socket
    face. The service bends are part of the length. Do not stretch a cable
    to hit these locations. Use the actual wire as the final gauge.
    """
    def port(i):
        return P11_X+PORTS[i], FACE-15, HUB_Z

    routes = {
        "IMU": (200, [(-84,-45,101),(-84,-66,101),(-77,-80,101),(-62,-89,101),
                      (20,-91,96),(32,-95,88),(port(0)[0],-93,84),port(0)]),
        "Pi": (200, [(-19,-39,116),(-19,-39,132),(-14,-51,135),(-8,-76,131),
                     (16,-95,111),(35,-102,91),(48,-96,84),port(2)]),
        "PCA": (150, [(47,-29,13),(47,-29,32),(59,-34,40),(65,-49,54),
                      (70,-73,67),(68,-88,76),(62,-96,82),(port(4)[0],-94,84),port(4)]),
    }
    # Axis-aligned obstacles for the right side of the lengthwise frame.
    # The first two come from main_side_support() and tray_post_40mm().
    support = ((44,-51.5,0),(52,-44,65))
    blocks = [support, ((28.5,-51.5,0),(35.5,-44.5,40)),
              ((-102,-51.5,65),(54,-36,75)), ((-110,-60,75),(54,60,79)),
              ((-40,-68,79),(56,-50,85)), ((44,-68,85),(52,-60,143)),
              ((-36,-68,85),(-28,-60,143)), ((-40,-68,143),(56,-60,149)),
              ((-28,-64,91),(36,64,94)), ((-165,-172,-45),(120,-82,62)),
              ((31,-77,71),(65,-68,97)), ((37,-72,97),(59,-68,136))]

    def hits(a, b):
        return all(x <= Y and X >= y for x,X,y,Y in zip(a[0],a[1],b[0],b[1]))

    # Nominal 6-pin housing. Same-side horizontal exit meets the column.
    require(hits(((39,-54,12),(55,-31,16)),support), "Check original obstruction")
    vertical = ((39,-31,13),(55,-27,32))
    require(not any(hits(vertical,b) for b in blocks), "Upright plug blocked")
    result = {}
    for name,(length,points) in routes.items():
        used = 0
        for a,b in zip(points,points[1:]):
            d = math.dist(a,b)
            used += d
            n = math.ceil(d/.5)
            for k in range(n+1):
                pt = [i+(j-i)*k/n for i,j in zip(a,b)]
                # 2 mm cable envelope plus half a sample between checkpoints.
                envelope = tuple([v+s for v in pt] for s in (-2.25,2.25))
                require(not any(hits(envelope,box) for box in blocks), f"{name} at {pt}")
                require(math.hypot(pt[0]-108,pt[1])>54.25, f"{name} near head sweep")
        require(used+15 <= length, f"Insufficient allowance on {name}")
        result[name] = dict(lead_mm=length, path_mm=round(used,1),
                            allowance_mm=round(length-used,1), points_mm=points)
    return result


def clear(a, b, label):
    if a.bounding_box().disjoint(b.bounding_box()):
        return
    hit = a & b
    require(hit is None or hit.volume < .0001, f"Interference at {label}")


def validate(p):
    require(p.is_valid and len(p.solids()) == 1, "Invalid plate")
    pcb = board()
    clear(p, pcb, "board")
    # Conservative straight approach for each plug, facing outward.
    sockets = [pad((4.8,7,4.4), (x,0,SEAT+PCB[2]+2.2)) for x in PORTS]
    lanes = [pad((4.9,8,25), (x,0,SEAT+PCB[2]+4.4+12.5)) for x in PORTS]
    hardware_set = [hardware(*xy) for xy in HOLES]
    for i, bolt in enumerate(hardware_set):
        clear(p, bolt, f"screw {i}")
        clear(pcb, bolt, f"PCB {i}")
        for part in sockets + lanes:
            clear(part, bolt, "socket / screw")
    frame = sensors_s1.bridge_side().mirror(Plane.XZ).translate((0,0,DECK_LIFT))
    bodies = [place(x) for x in [p,pcb,*sockets,*hardware_set,*lanes]]
    # Check both tie paths against the actual P11 solid. Straight segments
    # reserve space for the strap. Buckle and wire bends need a physical fit.
    for x,y in SLOTS:
        tie = pad((1.5,2.6,15), (x,y,-2))
        clear(tie,p,"tie slot")
        clear(place(tie),frame,"tie leg")
    for y in TIES:
        post = place(pad((8,4,8),(0,y,-4)))
        require(abs((post & frame).volume-post.volume)<.001,"Missing 8 x 8 upright")
        clear(place(pad((14,2.6,1.5),(0,y,-9))),frame,"strap behind rail")
    # Position of existing Pi R2 adapter, P6, tray and scanner bridge.
    # Bounds are intentionally larger than the relevant inboard surfaces.
    limits = {
        "right P11": frame,
        "P6": pad((164,120,4),(-28,0,77)),
        "Pi adapter": pad((64,128,3),(4,0,92.5)),
        "P12 underside": pad((175,140,4),(0,0,151)),
        "track envelope": pad((280,90,110),(0,-127,7)),
        "camera sweep proxy": pin(52,110,108,0,0),
    }
    for i, obj in enumerate(bodies):
        for label, obstacle in limits.items():
            clear(obj,obstacle,f"{i} / {label}")
    # Approach and removal also clear the track and bridge.
    approach = pad((36,48,30),(P11_X,FACE-24,HUB_Z))
    for label, obstacle in limits.items():
        clear(approach,obstacle,f"plug access / {label}")
    parts = [(frame,"P11 right", "#476175"), (bodies[0],"Bracket","#F0A344"),
             (bodies[1],"5625 envelope","#175C76")]
    for i, s in enumerate(sockets):
        parts.append((place(s),f"Socket {i+1} proxy","#E9EEF2"))
    for i, h in enumerate(hardware_set):
        parts.append((place(h),f"M2 stack {i+1}","#AEB9BE"))
    for shape, name, color in parts:
        shape.label, shape.color = name, Color(color)
    return Compound(children=[s for s,_,_ in parts])


def main():
    routes = example_routes()
    OUT.mkdir(exist_ok=True,parents=True)
    p = plate()
    assembly = validate(p)
    bed = p.translate(tuple(-v for v in p.bounding_box().min))
    bed.label = NAME
    stl, step = [OUT/(NAME+ext) for ext in (".stl",".step")]
    export_stl(bed,str(stl),tolerance=.015,angular_tolerance=.1)
    checks = validate_stl(stl,bed.volume)
    export_step(bed,str(step))
    copy = import_step(str(step))
    require(copy.is_valid and len(copy.solids()) == 1 and abs(copy.volume-bed.volume)<.01,
            "Invalid STEP round trip")
    export_step(assembly,str(OUT/"installed_reference.step"))
    checks.update(size_mm=[round(v,3) for v in bed.bounding_box().size],
                  step_round_trip=True, stl_sha256=sha256(stl.read_bytes()).hexdigest(),
                  hole_pitch_mm=[20.32,12.7], tie_heights_mm=[y+HUB_Z for y in TIES],
                  board_seat_mm=SEAT, plug_paths=5, physical_fit_tested=False)
    print(checks)
    checks["example_routes_only"] = routes
    (OUT/"checks.json").write_text(json.dumps(checks,indent=2)+"\n")


if __name__ == "__main__":
    main()
