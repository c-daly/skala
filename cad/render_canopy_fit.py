"""Render the exported shell meshes on the lengthwise assembly."""

import numpy as np
import check_lengthwise_shell as audit
import render_lengthwise_studio as studio
from print_lengthwise_shell import OUT
import argparse


def fitted(data, shapes):
    v, f, c, g = data
    keep = (g < 808) & (g != 2) & (g != 3)
    f, c, g = f[keep], c[keep], g[keep]
    v = v[: f.max() + 1]
    for name, m in shapes.items():
        mesh = m.to_mesh()
        faces = mesh.tri_verts.astype(np.int32)
        f = np.concatenate((f, faces + len(v)))
        v = np.concatenate((v, mesh.vert_properties[:, :3]))
        c = np.concatenate((c, np.zeros((len(faces), 3))))
        key = 814 if name.startswith("cover") else 816
        g = np.concatenate((g, np.full(len(faces), key, dtype=np.int32)))
    return v, f, c, g


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh")
    parser.add_argument("--width", type=int, default=1400)
    parser.add_argument("--spp", type=int, default=64)
    parser.add_argument("--views", nargs="+", choices=list(studio.views))
    args = parser.parse_args()
    if args.mesh:
        data = tuple(np.load(args.mesh).values())
    else:
        import lengthwise_shell_views as model

        model.assembly()
        data = model.mesh()
    shapes = audit.rebuild()
    if args.views:
        studio.views = {k: studio.views[k] for k in args.views}
    studio.render(fitted(data, shapes), args.width, args.spp, OUT)
