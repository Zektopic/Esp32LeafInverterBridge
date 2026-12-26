#!/usr/bin/env python3
"""Pictures of the case with the board in it:  xvfb-run python pictures.py [output folder] [picture ...]

The sunk lettering is shown filled in, as if painted.
"""
import sys, tempfile
from pathlib import Path
import cadquery as cq
import pyvista as pv
from PIL import Image, ImageChops
from case import HERE, NAME, load

pv.OFF_SCREEN = True
DARK, LIGHT, MID, INK = "#59667a", "#c3ccd8", "#aebaca", "#20262e"
out = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "out")
c = load(); tmp = Path(tempfile.mkdtemp())


def mesh(shape, n):
    f = tmp / f"{n}.stl"
    cq.exporters.export(shape, str(f), tolerance=0.05, angularTolerance=0.2)
    return pv.read(str(f))


part = {n: mesh(cq.importers.importStep(str(out / f"{NAME}-{n}.step")), n) for n in ("base", "lid")}
GREEN, GOLD, BLACK, SILVER = "#3c8f5c", "#c9a54a", "#2c2f34", "#c9ccd1"
board = []
for i, v in enumerate(cq.importers.importStep(str((HERE / c.s["model"]).resolve())).translate((0, 0, c.s["board"]["model_dz"])).solids().vals()):
    b = v.BoundingBox(); x, y, h, w = b.center.x, b.center.y, b.zmax, max(b.xlen, b.ylen)
    col = "#2a4f3d" if w > 76 else GREEN if h > 13 else BLACK if w > 6 or (h > 1.2 and w > 2.5) else SILVER
    board.append((mesh(cq.Workplane(v), f"s{i}"), col, 0))
thin = lambda z: cq.Workplane("XY").box(999, 999, c.p["text"] - 0.05, centered=(True, True, False)).translate((0, 0, z - c.p["text"]))
ink = [(mesh(q.intersect(thin(c.z_top)), f"ink{i}"), INK, 0) for i, q in enumerate(c.lettering())]


def shot(name, items, direction, zoom=1.0, up=(0, 0, 1)):
    pl = pv.Plotter(off_screen=True, window_size=(1800, 1200))
    pl.set_background("white")
    for m, col, dz in items:
        m = m.translate((0, 0, dz), inplace=False)
        pl.add_mesh(m, color=col, smooth_shading=True, split_sharp_edges=True, feature_angle=30, specular=0.15)
        e = m.extract_feature_edges(30, boundary_edges=False, non_manifold_edges=False)
        if e.n_points: pl.add_mesh(e, color="#333a44", line_width=1.2)
    pl.enable_anti_aliasing("ssaa")
    pl.camera_position = [tuple(d * 320 for d in direction), (0, 0, 0), up]
    pl.camera.view_angle = 14
    pl.reset_camera(); pl.camera.zoom(zoom)
    im = Image.fromarray(pl.screenshot(return_img=True)); pl.close()
    x0, y0, x1, y1 = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    w = max(x1 - x0, (y1 - y0) * 3 / 2) / 2 + 30        # trimmed to 3 : 2
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    full = Image.new("RGB", (int(2 * w), int(2 * w / 1.5)), "white")
    full.paste(im, (int(w - cx), int(w / 1.5 - cy)))
    full.save(out / f"case-{name}.png", optimize=True)


B, L = [(part["base"], DARK, 0)], [(part["lid"], LIGHT, 0)] + ink
up = lambda items, dz: [(m, col, z + dz) for m, col, z in items]
for name, args in {
        "closed": (B + L + board, (-0.5, -0.9, 0.8), 1.2),
        "terminals": (B + L + board, (0.6, 0.9, 0.75), 1.2),
        "open": (up(B, -22) + board + up(L, 30), (-0.55, -0.9, 0.55), 1.15),
        "top": (L + B + board, (0, -0.001, 1), 1.2, (0, 1, 0)),
        "lid-inside": (L, (0.35, -0.75, -0.8), 1.2)}.items():
    if len(sys.argv) < 3 or name in sys.argv[2:]:
        shot(name, *args)
