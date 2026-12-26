#!/usr/bin/env python3
"""Checks the finished case against the board. One line per check, exits 1 on a failure.

    python check.py [output folder] [--only fit|model]

"model" compares every solid of the board's STEP model with every part of the case, "fit" is the rest.
"""
import json, sys, tempfile
from pathlib import Path
import cadquery as cq
import numpy as np
import trimesh
from manifold3d import Error, Manifold, Mesh
from case import HERE, NAME, box, cyl, load

only = None
if "--only" in sys.argv:
    k = sys.argv.index("--only"); only = sys.argv[k + 1]; del sys.argv[k:k + 2]
out = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "out")
c = load(); s, p = c.s, c.p
case = {n: cq.importers.importStep(str(out / f"{NAME}-{n}.step")) for n in ("base", "lid")}
bad = 0


def say(ok, what, detail=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "FAIL  ") + what + (f": {detail}" if detail else ""))


def solid(shape, tol=0.02):
    f = Path(tempfile.mkdtemp()) / "a.stl"
    cq.exporters.export(shape, str(f), tolerance=tol, angularTolerance=0.2)
    m = trimesh.load(f)
    try:
        r = Manifold(Mesh(np.asarray(m.vertices, "f4"), np.asarray(m.faces, "u4")))
        return r if r.status() == Error.NoError and not r.is_empty() else None
    except Exception:
        return None


mesh = {n: solid(q, 0.01) for n, q in case.items()}
common = lambda n, w: (mesh[n] ^ w).volume()


def model():
    board = cq.importers.importStep(str((HERE / s["model"]).resolve())).translate((0, 0, s["board"]["model_dz"]))
    q = board.solids().vals()
    top, low = max(v.BoundingBox().zmax for v in q), min(v.BoundingBox().zmin for v in q)
    say(top <= c.z_ceil - 0.5, "tallest part of the model is under the lid", f"{top:.1f} of {c.z_ceil:.1f} mm")
    say(low >= c.z_floor + 0.5, "lowest lead of the model is over the floor", f"{low:.1f} of {c.z_floor:.1f} mm")
    hits = exact = 0
    for k, v in enumerate(q):
        m = solid(cq.Workplane(v))
        exact += m is None
        for n in case:
            x = common(n, m) if m else sum(i.Volume() for i in case[n].intersect(cq.Workplane(v)).vals())
            if x > 0.05:
                hits += 1; b = v.BoundingBox()
                say(False, f"board solid {k} hits the {n}", f"{x:.2f} mm3 near x {b.center.x:.1f}, y {b.center.y:.1f}, z {b.zmin:.1f} to {b.zmax:.1f}")
    say(not hits, f"{len(q)} solids of the board model compared with both parts of the case", f"{exact} as exact shapes")
    big = solid(cq.Workplane(max(q, key=lambda v: v.BoundingBox().zmax)).translate((0, 0, 5)))
    say(common("lid", big) > 1, "the comparison does notice a part that is too tall")


def fit():
    for n, q in case.items():
        v = q.val()
        say(q.solids().size() == 1 and v.isValid(), f"{n} is one valid solid")
        m = trimesh.load(out / f"{NAME}-{n}.stl")
        say(m.is_watertight and m.is_winding_consistent, f"{n} STL is closed")
        say(abs(m.volume / v.Volume() - 1) < 0.01, f"{n} STL matches the solid", f"{m.volume / 1000:.1f} cm3")
    names = list(case)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            say(common(a, mesh[b]) < 0.02, f"{a} and {b} do not overlap", f"{common(a, mesh[b]):.3f} mm3")
    part = lambda q, m=0: solid(box(q["x0"] - m, q["x1"] + m, q["y0"] - m, q["y1"] + m, 0.01, q["h"] + m))
    for q in s["terminals"] + s["windows"] + s["parts"]:
        v = max(common(n, part(q, 0.25)) for n in case)
        say(v < 0.01, f"{q['ref']} has 0.25 mm of air or more all round", f"{v:.2f} mm3" if v >= 0.01 else "")
    for t in s["terminals"]:
        w = max(common(n, solid(box(t["x0"], t["x1"], t["y1"], c.d + 25, 0.5, t["h"]))) for n in case)
        say(w < 0.01, f"{t['ref']} front is open: wires and the release slots above them")
        w = max(common(n, solid(box(t["cable"] - 3.5, t["cable"] + 3.5, c.outer[3] + 0.05, c.d + 25, c.z_bot + p["ear_t"] + 0.1, 13))) for n in case)
        say(w < 0.01, f"{t['ref']} cable has room down to the shelf")
    u = s["usb"]
    w = max(common(n, solid(box(u["x"] - 6.175, u["x"] + 6.175, c.d + 0.4, c.d + 30, u["z"] - 3.25, u["z"] + 3.25))) for n in case)
    say(w < 0.01, f"{u['ref']} takes the largest plug that USB-C allows", "12.35 x 6.5 mm")
    for q in s["windows"]:
        w = max(common(n, solid(box(q["x0"] - .1, q["x1"] + .1, q["y0"] - .1, q["y1"] + .1, 0, 60))) for n in case)
        say(w < 0.01, f"{q['ref']} is open from above")
    for q in s["leds"]:
        w = max(common(n, solid(cyl(q["x"], q["y"], p["led_bore"] - 0.1, q["z"], 60))) for n in case)
        say(w < 0.01, f"{q['ref']} shows through")
    for q in s["buttons"]:
        w = max(common(n, solid(cyl(q["x"], q["y"], p["pin_bore"] - 0.2, q["z"], 60))) for n in case)
        say(w < 0.01, f"{q['ref']} can be pressed with a thin stick", f"{c.z_top - q['z']:.1f} mm down")
    in_lid = c.screw_tip
    deep = common("lid", solid(cyl(*c.holes[0][:2], 3.1, 0.1, in_lid + 0.5)))
    say(in_lid >= 6 and deep < 0.01, f"M3x{p['screw']} goes right through the insert and has room behind it", f"{in_lid:.1f} mm into the lid post")


for n, f in (("fit", fit), ("model", model)):
    if only in (None, n):
        f()
print("PASSED" if not bad else f"{bad} FAILED", "|", s["status"])
sys.exit(bool(bad))
