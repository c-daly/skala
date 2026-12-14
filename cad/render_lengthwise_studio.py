"""Studio views of the provisional CAD, using Mitsuba 3.9 and Pillow.
Run from repo root with .venv/bin/python cad/render_lengthwise_studio.py
Install Mitsuba into a separate import path if desired.
"""

import argparse
from pathlib import Path
import mitsuba as mi
import numpy as np
from PIL import Image

mi.set_variant("llvm_ad_rgb")
T = mi.ScalarTransform4f
out = Path(__file__).resolve().parents[1] / "docs/concept"
views = {
    "front-quarter": (1, -1, 0.52),
    "rear": (-1, 0, 0.172),
    "rear-left": (-1, 1, 0.50),
    "front": (1, 0, 0.172),
    "left": (0, 1, 0.172),
}


def rgb(v):
    return dict(type="rgb", value=v)


def plastic(color, rough=0.32):
    return dict(
        type="roughplastic",
        diffuse_reflectance=rgb(color),
        alpha=rough,
        distribution="ggx",
    )


def surface(i):
    if i >= 814:
        return ("canopy", "accent", "body", "steel")[i - 814]
    if i == 174:
        return "omit"  # review diagram's USB edge marker
    if i in (45, 46):
        return "case"
    if i in (173, 176, 178, 191, 659, 660, 661):
        return "pcb"
    if i in (211, 212, 759):
        return "glass"
    if i in (54, 55, 114, 115):
        return "wheel"
    if (
        14 <= i <= 44
        or 192 <= i <= 203
        or i in (207, 208, 209)
        or 169 <= i <= 172
        or 179 <= i <= 186
    ):
        return "steel"
    if 10 <= i <= 13 or 68 <= i <= 107 or 128 <= i <= 167:
        return "rubber"
    if i > 217 and i < 808 and i not in (755, 756, 757, 758):
        return "small"
    return "body"


def make_scene(data):
    v, f, _, ids = data
    assert ids.max() in (816,817) and np.allclose(
        v[f[ids == 173]].min((0, 1)), [-12, -42.5, 100]
    )
    mats = {
        "body": plastic(0.033, 0.27),
        "rubber": plastic(0.015, 0.52),
        "canopy": plastic(0.043, 0.23),
        "accent": plastic([0.75, 0.009, 0.006], 0.18),
        "case": plastic(0.024, 0.17),
        "pcb": plastic([0.014, 0.16, 0.075]),
        "small": plastic(0.11, 0.24),
        "wheel": dict(
            type="roughconductor",
            material="Al",
            alpha=0.34,
            specular_reflectance=rgb(0.56),
        ),
        "steel": dict(type="roughconductor", material="Al", alpha=0.19),
        "glass": plastic([0.006, 0.024, 0.047], 0.045),
    }
    scene = dict(
        type="scene",
        integrator=dict(type="path", max_depth=5, rr_depth=3),
        fill=dict(type="constant", radiance=rgb(0.52)),
        floor=dict(
            type="rectangle",
            to_world=T().translate([0, 0, float(v[:, 2].min()) - 0.01]).scale(50000),
            bsdf=dict(type="diffuse", reflectance=rgb([0.53, 0.55, 0.59])),
        ),
    )
    for j, (pos, size, power) in enumerate(
        [
            ([390, 230, 580], [310, 220, 1], 5),
            ([-370, -200, 450], [240, 190, 1], 7),
            ([-200, 360, 510], [150, 155, 1], 4),
        ]
    ):
        scene["softbox" + str(j)] = dict(
            type="rectangle",
            to_world=T()
            .look_at(origin=pos, target=[0, 0, 70], up=[0, 0, 1])
            .scale(size),
            emitter=dict(type="area", radiance=rgb(power)),
        )
    labels = np.array([surface(i) for i in range(818)])[ids]
    for key, mat in mats.items():
        if not np.any(labels == key):
            continue
        indices, faces = np.unique(f[labels == key].ravel(), return_inverse=True)
        props = mi.Properties()
        props["bsdf"] = mi.load_dict(mat)
        mesh = mi.Mesh(
            key,
            len(indices),
            faces.size // 3,
            props,
        )
        params = mi.traverse(mesh)
        params["vertex_positions"] = v[indices].ravel()
        params["faces"] = faces.astype(np.uint32).ravel()
        params.update()
        scene[key] = mesh
    return mi.load_dict(scene)


def render(data, width, spp, dest):
    scene = make_scene(data)
    v = data[0]
    for name, eye in views.items():
        direction = np.array(eye) / np.linalg.norm(eye)
        right = np.cross([0, 0, 1], direction)
        right /= np.linalg.norm(right)
        up = np.cross(direction, right)
        coords = v @ np.array([right, up, direction]).T
        distance = 1250
        xy = coords[:, :2] / (distance - coords[:, 2:])
        mid = (xy.max(0) + xy.min(0)) / 2
        target = (right * mid[0] + up * mid[1]) * distance
        xy = (coords[:, :2] - mid * distance) / (distance - coords[:, 2:])
        fov = np.degrees(2 * np.arctan(np.max(np.abs(xy) * [1, 1.4]) * 1.10))
        sensor = mi.load_dict(
            dict(
                type="perspective",
                fov=float(fov),
                fov_axis="x",
                near_clip=920,
                to_world=T().look_at(
                    origin=target + direction * distance, target=target, up=up
                ),
                film=dict(
                    type="hdrfilm",
                    width=width,
                    height=round(width / 1.4),
                    filter=dict(type="gaussian"),
                ),
            )
        )
        print(name, flush=True)
        pixels = 0
        for j in range(0, spp, 8):
            count = min(8, spp - j)
            pixels += (
                np.array(mi.render(scene, sensor=sensor, spp=count, seed=j))
                * count
                / spp
            )
        x = np.maximum(pixels, 0) * 0.89
        y = x * (2.51 * x + 0.03) / (x * (2.43 * x + 0.59) + 0.14)
        Image.fromarray(
            (np.clip(y, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
        ).save(dest / f"lengthwise-canopy-{name}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh", type=Path)
    parser.add_argument("--width", type=int, default=1540)
    parser.add_argument("--spp", type=int, default=128)
    parser.add_argument("--views", nargs="+", choices=list(views))
    parser.add_argument("--out", type=Path, default=out)
    args = parser.parse_args()
    if args.views:
        views = {key: views[key] for key in args.views}
    if args.mesh:
        data = tuple(np.load(args.mesh).values())
    else:
        import lengthwise_shell_views as model

        model.assembly()
        data = model.mesh()
    from lengthwise_canopy import enclose

    render(enclose(data), args.width, args.spp, args.out)
