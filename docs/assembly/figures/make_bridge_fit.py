"""Make the step 7 bridge illustration and full-size comparison sheet.

Run .venv/bin/python docs/assembly/figures/make_bridge_fit.py [--preview-dir DIR].
The section, end elevation and bench outlines all come from the exported STLs.
"""

import argparse
import sys
from pathlib import Path

import cairosvg
from manifold3d import CrossSection

from make_s1_figures import Drawing, FIGURE_PARTS, HERE, INK, MUTED, ROOT

sys.path.insert(0, str(ROOT / "cad"))
import check_bridge_fit as fit


TEAL, MINT = "#086961", "#ade6d9"
BLUE, ICE = "#305d84", "#dceaf5"
RUST, GOLD = "#a3421e", "#ffd293"
STEEL = "#92a8bb"


def contour(d, shape, xy, fill, line, stroke=1.5):
    paths = []
    for loop in shape.simplify(0.005).to_polygons():
        points = (xy(x, y) for x, y in loop)
        paths.append("M" + " L".join(f"{x:.3f} {y:.3f}" for x, y in points) + " Z")
    d.elements.append(f'<path d="{" ".join(paths)}" fill="{fill}" fill-rule="evenodd" '
                      f'stroke="{line}" stroke-width="{stroke}"/>')


def elevation(deck, frames, plate):
    d = Drawing("v2-bridge-feet", "7   How the LiDAR feet reach the upper deck",
                "Rear view   /   Look from the cable slot toward the camera. Both tabs on each frame point inward.", 665)
    # Rotating the mesh maps (X,Y,Z) to (−Z,Y,X) for both the projection and cut.
    def end(u, v):
        return 327 - 4 * v, 466 + 4 * (u + fit.Z + 4)

    for part, fill, edge in ((deck, ICE, BLUE), (plate, GOLD, RUST),
                             *((frame, MINT, TEAL) for frame in frames.values())):
        contour(d, part.rotate((0, -90, 0)).project(), end, fill, edge, 2)
    for s, name in ((1, "P11L"), (-1, "P11R")):
        x = 327 - s * 56 * 4
        d.line(x, 431, x, 505, RUST, 2, dash=True)
        d.line(x - s * 32, 140, x - s * 32, 212, RUST, 2, dash=True)
        d.text(x, 305, name, 18, TEAL, True, "start" if s > 0 else "end")
        d.line(x - s * 16, 421, x + s * 41, 421, TEAL, 3)
        d.path(f"M{x+s*42} 421 l{-s*12} -7 v14 Z", TEAL, TEAL)
    d.dim(71, 583, 139, "128 mm across the top holes", RUST)
    d.text(327, 236, "P12   /   136 mm wide", 19, RUST, True, "middle")
    d.text(327, 357, "Uprights outside P6", 21, TEAL, True, "middle")
    d.text(327, 393, "Feet pointing inward", 19, TEAL, False, "middle")
    d.text(327, 448, "P6   /   120 mm wide", 19, BLUE, True, "middle")
    d.dim(103, 551, 531, "112 mm across the feet", RUST)
    d.text(327, 581, "Each upright overhangs the edge by 8 mm.", 18, INK, True, "middle")
    d.line(627, 108, 627, 594, "#c6d3db")

    d.text(660, 133, "Rear left foot   /   enlarged section", 21, INK, True)
    d.text(660, 163, "Outside", 16, MUTED)
    d.text(1160, 163, "Toward centre  →", 16, MUTED, anchor="end")

    def cut(u, v):
        return 686 + 12 * (68 - v), 380 + 12 * (u + fit.Z + 4)

    # Stop before the next through-hole in P6.
    crop = CrossSection.square((20, 18)).translate((-(fit.Z + 20), 50))
    for part, fill, edge in ((deck, ICE, BLUE), (frames["left"], MINT, TEAL)):
        section = part.rotate((0, -90, 0)).slice(-32) ^ crop
        contour(d, section, cut, fill, edge, 2)
    # Section of the M3×16, Ø7 × 0.5 washers and 5.5 AF × 4 nyloc.
    x = cut(0, 56)[0]
    d.rect(x-18, 242, 36, 192, STEEL)
    d.rect(x-33, 434, 66, 36, STEEL, radius=4)
    d.rect(x-33, 254, 66, 48, STEEL, radius=4)
    d.rect(x-28, 257, 56, 11, "#425b70")
    for y in (302, 428):
        for shift in (-42, 19.2):
            d.rect(x+shift, y, 22.8, 6, GOLD, RUST)
    for y, edge, text in ((271, 864, "M3 nyloc"), (305, 873, "Ø7 washer"),
                          (343, 903, "P11 foot   6 mm"), (401, 903, "P6   4 mm"),
                          (431, 873, "Ø7 washer"), (458, 864, "M3×16   ↑")):
        d.line(edge, y, 992, y, MUTED, 1.5)
        d.text(1003, y+6, text, 17, INK, True)
    d.line(782, 428, 782, 505, BLUE, 1.5, dash=True)
    d.line(830, 470, 830, 505, RUST, 1.5, dash=True)
    d.dim(782, 830, 503, "")
    d.text(849, 509, "4 mm from edge to centre", 17, RUST, True)
    d.text(660, 551, "10 mm of each tab rests on P6.", 19, TEAL, True)
    d.text(660, 582, "The washer clears the edge by just 0.5 mm.", 17)
    return d


def sheet(d, deck, frames):
    # US Letter at 6 drawing units per mm. Only the lower plan is 1:1.
    d.elements[0] = ('<svg xmlns="http://www.w3.org/2000/svg" width="612pt" '
                     'height="792pt" viewBox="0 0 1295.4 1676.4">')
    d.elements.insert(4, '<g transform="translate(47.7 32)">')
    d.elements.append("</g>")
    d.line(80, 646, 1215, 646, "#c6d3db")
    d.text(80, 686, "Compare P6 and both feet at actual size", 25, INK, True)
    d.text(80, 721, "Print at 100%. Check the 50 mm bar. Place each frame on its outline with the longer tab forward.", 20)

    def plan(x, y):
        return 647.7 + (x+28)*6, 1172 - y*6

    contour(d, deck.slice(fit.Z + 2), plan, "#f1f6fa", "#a8bbc9", 1)
    for frame in frames.values():
        contour(d, frame.slice(fit.Z + 7), plan, MINT, TEAL, 2)
    for sign in (1, -1):
        d.line(*plan(-40, 60 * sign), *plan(48, 60 * sign), BLUE, 2, dash=True)
    for x, name in ((-32, "ROW 11"), (40, "ROW 2")):
        d.text(plan(x, 0)[0], 797, name, 18, RUST, True, "middle")
    for x, y in fit.sensors.BRIDGE_FEET:
        u, v = plan(x, y)
        d.circle(u, v, 10.2, "white", RUST, 2)
        d.line(u-17, v, u+17, v, RUST, 1.5)
        d.line(u, v-17, u, v+17, RUST, 1.5)
    d.text(550, 791, "P11L", 19, TEAL, True, "end")
    d.text(550, 1570, "P11R", 19, TEAL, True, "end")
    d.text(159, 791, "REAR    /    CABLE SLOT", 18, BLUE, True)
    d.text(159, 1570, "P6    /    164 × 120 mm", 18, BLUE, True)
    d.text(114, 1178, "←", 28, BLUE, True, "middle")
    d.text(1182, 1178, "→", 28, TEAL, True, "middle")
    d.text(1190, 1134, "FRONT", 17, TEAL, True, "middle")
    d.rect(490, 1107, 568, 134, "white", "#d7e4ec", 8)
    d.text(774, 1142, "Count rows 2 and 11 from the front", 22, INK, True, "middle")
    d.text(774, 1180, "72 mm along each frame   •   112 mm across", 19, RUST, True, "middle")
    d.text(774, 1216, "The dashed lines mark the long edges of P6.", 19, BLUE, False, "middle")
    d.line(156, 1618, 456, 1618, INK, 3)
    for x in (156, 456):
        d.line(x, 1607, x, 1629, INK, 3)
    d.text(474, 1625, "50 mm", 19, INK, True)
    d.text(1140, 1625, "Skala v2   /   Fit check only. Leave P6 undrilled.", 18, MUTED, anchor="end")
    data = "\n".join([*d.elements, "</g>", "</svg>"])
    cairosvg.svg2pdf(bytestring=data.encode(), write_to=str(HERE.parent / "Skala-P6-Bridge-Fit.pdf"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview-dir", type=Path)
    args = parser.parse_args()
    deck, frames, plate = fit.check()
    drawing = elevation(deck, frames, plate)
    FIGURE_PARTS[drawing.name] = ()
    drawing.save(args.preview_dir)
    sheet(elevation(deck, frames, plate), deck, frames)
