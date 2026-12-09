"""Render the plate STLs and board footprints on the retained deck in robot XY."""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from build123d import import_step

from replacement_board_mounts import HERE, IMU, OPENRB, OUT

sys.path.insert(0, str(HERE.parent / "docs/assembly/figures"))
from make_completed_sensor_view import render


def main():
    receipt = json.loads((OUT / "validation.json").read_text())["parts"]
    image = Image.new("RGB", (1440, 810), "#f5f5f2")
    draw = ImageDraw.Draw(image)
    font_dir = "/usr/share/fonts/truetype/dejavu/DejaVuSans"

    def text(x, y, label, size=20, color="#23323d", bold=False):
        font = ImageFont.truetype(font_dir + ("-Bold" if bold else "") + ".ttf", size)
        draw.text((x, y), label, fill=color, font=font)

    def xy(x, y):
        return 594 + 4.65 * x, 414 - 4.65 * y

    def rect(x0, y0, x1, y1, fill):
        draw.rectangle((xy(x0, y1), xy(x1, y0)), fill=fill)

    def dot(x, y, r, fill):
        draw.ellipse((xy(x-r, y+r), xy(x+r, y-r)), fill=fill)

    text(45, 27, "Skala   /   OpenRB and BNO085 mounts", 34, bold=True)
    text(45, 91, "Placement on the retained deck", 22, bold=True)
    text(705, 96, "Front  →", 19)
    deck = import_step(str(HERE / "out/step/deck_p0.step")).translate((-28, 0, 60))
    vertices, faces = deck.tessellate(0.08, 0.15)
    for triangle in np.array([tuple(v) for v in vertices])[faces]:
        draw.polygon([xy(x, y) for x, y, z in triangle], fill="#d0d6d8")
    rect(-12, -42.5, 44, 42.5, "#b4c2c4")
    text(*xy(-8, 4), "Pi 5", 20, "#52656d")
    dtype = np.dtype([("normal", "<f4", 3), ("xyz", "<f4", (3, 3)), ("attr", "<u2")])
    for spec, iso_y in ((OPENRB, 179), (IMU, 457)):
        raw = (OUT / (spec.name + ".stl")).read_bytes()
        tris = np.frombuffer(raw, dtype=dtype, offset=84)["xyz"].astype(float)
        origin = receipt[spec.name]["stl_origin_on_robot_mm"]
        for triangle in tris + origin:
            draw.polygon([xy(x, y) for x, y, z in triangle], fill="#34434a")
        cx, cy = spec.center
        w, h, _ = spec.pcb_size
        rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, "#367a70")
        for x, y in spec.board_holes:
            dot(x, y, 1.3, "#e1d7b7")
        for x, y in spec.column_xy:
            dot(x, y, 3.25, "#eaa665")
            dot(x, y, 1.4, "#37444c")
        count = len(tris)
        scene = (tris.reshape(-1, 3), np.arange(3 * count).reshape(-1, 3),
                 np.tile((98, 116, 128), (count, 1)), np.zeros(count))
        pic, _ = render(scene, (-0.6, -1, 1), 420, 178)
        image.paste(pic, (960, iso_y), pic)
    rect(-98, 19, -93, 27, "#d9e4e4")
    rect(-36, 19, -31, 27, "#92b774")
    text(*xy(-90, 26), "OpenRB-150", 17, "white", True)
    text(*xy(-94, -29), "BNO085", 16, "white", True)
    text(*xy(-103, 45), "USB-C", 15)
    text(*xy(-45, 45), "Motor power", 15)
    text(*xy(-57, -29), "Relocated column", 15)
    text(959, 91, "Parts as printed", 22, bold=True)
    text(959, 156, "OpenRB-150", 19, bold=True)
    text(959, 355, "90 × 30 × 13 mm", 18)
    text(959, 435, "BNO085", 19, bold=True)
    text(959, 633, "50 × 30 × 8 mm", 18)
    text(45, 729, "Orange   M3 deck-column screws", 18, "#96582b")
    text(445, 729, "Green   PCB footprints", 18, "#306b60")
    text(959, 729, "Both print flat, bosses up.", 18)
    image.save(OUT / "placement.png")


if __name__ == "__main__":
    main()
