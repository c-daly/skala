"""Center the Pi PCB on the original P10, preserving its outline/base holes.

Review geometry only: the retained base holes are partly under the centered PCB.
"""
import json
from pathlib import Path
from build123d import Align, Axis, Box, Compound, export_step, export_stl, fillet
import upper_s1 as U
from export_s0_fit import validate_stl

OUT = Path(__file__).resolve().parent / 'review/pi5-centered-original'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = Box(64, 96, 3, align=(Align.CENTER, Align.CENTER, Align.MIN))
    p = fillet(p.edges().filter_by(Axis.Z), 4)
    board_holes = [(x, y) for x in (-24.5, 24.5) for y in (-39, 19)]
    base_holes = [(x, y) for x in (-24, 24) for y in (-40, 40)]
    for holes, r in ((board_holes, 1.35), (base_holes, 1.7)):
        for x, y in holes:
            p -= U.cylinder(r, 5, (x, y, -1))
    window = Box(34, 50, 5)
    p -= fillet(window.edges().filter_by(Axis.Z), 5).translate((0, 0, 1.5))
    pcb = Box(56, 85, 1.6, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((0, 0, 9))
    for x, y in board_holes:
        pcb -= U.cylinder(1.35, 4, (x, y, 8))
    blocked = []
    for xy in base_holes:
        hit = pcb & U.cylinder(3, 40, (*xy, 3))
        if hit is not None and hit.volume > 1e-6:
            blocked.append(xy)
    assert len(blocked) == 4
    assert p.is_valid and len(p.solids()) == 1
    # The old lower hole at y=-40 and relocated Pi hole y=-39 nearly coincide.
    # Report that failure instead of presenting a print-ready replacement.
    min_spacing = min(((x-a)**2+(y-b)**2)**.5 for x,y in board_holes for a,b in base_holes)
    printable = p.translate((32, 48, 0))
    export_stl(printable, str(OUT/'centered-review-only.stl'), tolerance=.025, angular_tolerance=.1)
    mesh = validate_stl(OUT/'centered-review-only.stl', printable.volume)
    export_step(Compound(children=[p, pcb]), str(OUT/'centered-review-only.step'))
    report = dict(plate_size_mm=[64,96,3], pcb_size_mm=[56,85,1.6],
                  board_holes=board_holes, base_holes=base_holes,
                  blocked_base_holes=blocked, minimum_board_to_base_hole_spacing_mm=min_spacing,
                  hole_bores_overlap=min_spacing < 1.35+1.7, mesh=mesh,
                  status='REVIEW ONLY: centered board, but lower fixings obstructed and two hole pairs overlap. Do not print.')
    (OUT/'review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
