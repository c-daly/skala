"""Render a common assembly for shell review. Preview only, dimensions in mm."""

import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from build123d import Axis, Plane, import_step
import lengthwise_batteries as B
import pi5_adapter as P
import replacement_board_mounts as M
import camera_cradle_integral as C
import camera_yoke_integral as Y
import shell_s1 as H
import sensors_s1 as S
import lidar_carrier_forward20 as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs/assembly/figures"))
import make_completed_sensor_view as R  # noqa: E402

dark, metal, green = (74, 83, 95), (183, 193, 202), (44, 157, 118)
parts = {}


def add(name, shape, color=dark):
    assert name not in parts
    parts[name] = shape, color


def assembly():
    hardware, loops = B.check(B.parts())
    add("chassis", B.base.body_parts()["existing_chassis"])
    dz = B.MAIN_UNDERSIDE - 60
    add("deck", B.base.body_parts()["existing_deck"].translate((0, 0, dz)), metal)
    for name, shape in {**B.installed(B.parts()), **loops}.items():
        add(name, shape)
    for name, shape in hardware.items():
        add("fixing " + name, shape, metal)
    add("TalentCell", B.battery_envelope(B.TALENTCELL), (49, 147, 151))
    add("drive", B.battery_envelope(B.DRIVE_PACK), (219, 144, 61))
    add("PCA plate", B.pca.plate().translate((48, 0, 4)))
    module = B.base.module_parts()
    for side in B.SIDES:
        add(f"riser {side}", B.pca.spacer().translate((48, 32 * side, 0)))
        for x in (-16, 32):
            p = B.base.bracket().translate((x, 0, 0))
            add(f"bracket {x} {side}", p if side == 1 else p.mirror(Plane.XZ))
        for name, p in module.items():
            add(
                f"track {side} {name}",
                B.base.to_robot(p, side),
                metal if "sprocket" in name else dark,
            )
    add("R2", P.plate().translate((16, 0, 76 + dz)))
    pcb = S.box((56, 85, 1.6), (16, 0, 85.8 + dz))
    for x, y in P.BOARD:
        pcb -= S.cyl(1.35, 4, (x, y, 84 + dz))
        add(f"spacer {x} {y}", P.U.ring(5, 3.2, 6, (x, y, 79 + dz)), metal)
    assert pcb.bounding_box().max.Y == 42.5 and max(y for x, y in P.BOARD) == 19
    add("Pi", pcb, green)
    # Highlight the USB edge of the board without inventing port shapes.
    add("USB edge", S.box((56, 0.1, 1.6), (16, 42.55, 85.8 + dz)), (255, 78, 44))
    columns = list(P.BASE)
    for spec in (M.OPENRB, M.IMU):
        add(spec.name, M.installed_mount(spec).translate((0, 0, dz)))
        add(
            spec.name + " board",
            S.box(
                spec.pcb_size, (*spec.center, spec.board_z + dz + spec.pcb_size[2] / 2)
            ),
            green,
        )
        columns.extend(spec.column_xy)
    for xy in columns:
        add(str(xy), P.U.standoff(12, xy, 64 + dz), metal)
    sensors = S.sensor_static()
    sensors["bridge_plate"] = F.revised(S.lidar_bridge(), 134, 4)
    sensors["interface_carrier"] = F.carrier()
    for name, p in sensors.items():
        if name.startswith(("a1_motor", "a1_rotor", "camera_base", "pan_servo")):
            continue
        add(
            name,
            p.translate(
                (
                    20 if "interface_column" in name else 0,
                    -10 if "hat" in name else 0,
                    dz,
                )
            ),
            green if name == "audio_hat" else metal if "column" in name else dark,
        )
    for name, (p, color) in R.L.parts().items():
        add(name, p.translate((0, 0, dz)), color)
    add("base", B.pan.base())
    add("servo", B.pan.servo())
    add("yoke", S.yaw(Y.yoke(), 0))
    add("tilt", S.yaw(S.tilt_servo(), 0))
    cradle = C.cradle()
    for y, z in S.CAMERA_HOLES:
        cradle -= S.cyl(2.26, 8.01, (-10, y, C.Z + C.old.CAMERA_OFFSET[2] + z), "x")
    add("cradle", S.yaw(cradle, 0))
    camera = import_step(str(C.CAD / "vendor/raspberrypi/camera3_standard.stp"))
    camera = (
        camera.rotate(Axis.Y, -90)
        .rotate(Axis.X, 180)
        .translate((S.PAN_X - 10, 12.5, C.Z + 14.4 + C.old.CAMERA_OFFSET[2]))
    )
    for i, p in enumerate(camera.solids()):
        add(f"camera {i}", p, green if p.bounding_box().size.Y > 20 else dark)
    # Independent concept panels. Reserve the left-side port opening.
    for side in B.SIDES:
        panel = H.xz_plate(
            [(-145, 76), (-145, 103), (-110, 129), (30, 129), (43, 106), (43, 76)]
        )
        for x in range(-100, 25, 9):
            slot = (
                S.box((4, 8, 14), (0, 0, 0)).rotate(Axis.Y, 25).translate((x, 93, 118))
            )
            panel -= slot
        if side == 1:
            panel -= S.box((64, 10, 30), (16, 93, 95))
        for x in (-84, 36):
            arm = S.box((12, 40.5, 8), (x, 71.75, 70)) + S.box((12, 4, 14), (x, 90, 80))
            if x == 36 and side == 1:
                arm -= S.box((14, 6, 9), (36, 90, 84.5))
            add(f"arm {x} {side}", arm if side == 1 else arm.mirror(Plane.XZ))
        add(
            f"panel {side}",
            panel if side == 1 else panel.mirror(Plane.XZ),
            (100, 111, 126),
        )
    for name, (part, _) in parts.items():
        if not name.startswith(("panel ", "arm ")):
            continue
        for other, (solid, _) in parts.items():
            if name == other:
                continue
            a, b = part.bounding_box(), solid.bounding_box()
            if all(
                min(x, y) > max(u, v) + 1e-5
                for x, y, u, v in zip(a.max, b.max, a.min, b.min)
            ):
                common = part & solid
                assert not common or common.volume < 0.001, (name, other)


def mesh():
    chunks = []
    offset = 0
    for i, (shape, color) in enumerate(parts.values()):
        v, f = shape.tessellate(0.12, 0.24)
        chunks.append(
            (
                np.array([tuple(p) for p in v], np.float32),
                np.asarray(f, np.int32) + offset,
                np.tile(color, (len(f), 1)),
                np.full(len(f), i, np.int32),
            )
        )
        offset += len(v)
    return tuple(np.concatenate(a) for a in zip(*chunks))


views = [
    ("Rear", (-1, 0, 0)),
    ("Rear left", (-1, 1, 0.42)),
    ("Front", (1, 0, 0)),
    ("Robot left", (0, 1, 0)),
]


def draw(i):
    title, eye = views[i]
    im, project = R.render(scene, eye, 1500, 1080)
    base = Image.new("RGB", im.size, "#f1f4f6")
    base.paste(im, mask=im.getchannel("A"))
    return base.resize((750, 540), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    assembly()
    scene = mesh()
    canvas = Image.new("RGB", (1500, 1330), "#f1f4f6")
    d = ImageDraw.Draw(canvas)

    def label(x, y, s, size):
        d.text(
            (x, y), s, font=ImageFont.truetype("DejaVuSans.ttf", size), fill="#152f44"
        )

    label(
        25,
        15,
        "SKALA    /    Shell study     •     CAD review     /     provisional side panels",
        31,
    )
    label(
        25,
        62,
        "Teal   TalentCell       Ochre   3S pack       Green   boards       Red   Pi USB edge facing robot left (+Y)",
        21,
    )
    with ProcessPoolExecutor(4, mp_context=get_context("fork")) as pool:
        for i, im in enumerate(pool.map(draw, range(4))):
            x, y = i % 2 * 750, 100 + i // 2 * 575
            canvas.paste(im, (x, y + 32))
            label(x + 25, y, views[i][0], 23)
    label(
        25,
        1257,
        "Nominal envelopes and simplified hardware. Side panels and arms shown without fasteners. Roof design pending.",
        20,
    )
    label(
        25,
        1290,
        "Cooler, cables, board connectors and some electronics omitted. No physical fit or airflow claim.",
        20,
    )
    canvas.save(ROOT / "docs/concept/lengthwise-shell-cad-review.png")
