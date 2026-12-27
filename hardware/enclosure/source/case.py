#!/usr/bin/env python3
"""3D printable case for the LEAF inverter bridge v1.0: base and lid.

    python case.py [output folder]

Board numbers are in board.json, the shape of the case is below.

Coordinates (mm): origin at the lower left corner of the board seen from the top, x right,
y up, z = 0 on the TOP face of the board. The case splits at z = 0, so the lid goes
straight down over the terminals. No part needs print supports.
"""
import json, sys
from pathlib import Path
import cadquery as cq

HERE = Path(__file__).parent
NAME = "leaf-bridge"
P = dict(
    wall=2.4, floor=3.0, lid=2.4,   # shell thickness
    gap=0.6,                        # board edge to wall
    under=4.2,                      # space under the board, for soldered leads
    head=1.3,                       # space above the tallest part
    seam=0.2,                       # lid wall stays this far off the base: the posts clamp first
    lip_h=1.6, lip_t=1.0, lip_c=0.2,   # lip on the base, and its clearance in the lid
    corner=4.0, chamfer=1.0,        # outer vertical corner radius, edge chamfer
    post_d=7.0, screw_d=3.4, csk_d=6.6,    # M3 countersunk, from below
    insert_d=4.0, insert_h=6.5,     # M3 heat-set insert, 4 mm hole
    screw=16,                       # M3 x 16 through the base
    led_bore=2.2, led_wall=0.9, led_gap=0.5,    # light tubes
    pin_bore=2.8, pin_wall=0.9, pin_gap=0.7,    # guide tubes for a thin stick on RESET and BOOT
    text=0.5, text_size=4.0,
    ear=13.0, ear_w=22.0, ear_t=3.0, slot=(9.0, 4.5),   # mounting ears, slot for M4 or a cable tie
    shelf=11.0, tie=(2.2, 5.0),     # shelf in front of the terminals, two slots per cable for a tie
    tie_wall=2.6,                   # plastic left outside the outer slots, so that a tight tie can't tear them out
)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(x, y, d, z0, z1):
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


class Case:
    def __init__(self, spec):
        self.s, self.p = spec, dict(P, **spec.get("case", {}))
        p, b = self.p, spec["board"]
        self.w, self.d, self.t, self.holes = b["width"], b["depth"], b["thickness"], b["holes"]
        g, w = p["gap"], p["wall"]
        self.inner = (-g, self.w + g, -g, self.d + g)
        self.outer = self.grown(w)
        self.z_floor = -self.t - p["under"]          # inside of the floor
        self.z_bot = self.z_floor - p["floor"]
        self.z_ceil = b["max_above"] + p["head"]     # inside of the lid
        self.z_top = self.z_ceil + p["lid"]
        self.r_in = max(p["corner"] - w, 0.5)
        self.screw_tip = self.z_bot + 0.3 + p["screw"]

    # --- helpers -----------------------------------------------------------
    def slab(self, rect, z0, z1, r):
        return box(*rect, z0, z1).edges("|Z").fillet(r)

    def grown(self, by):
        i = self.inner
        return (i[0] - by, i[1] + by, i[2] - by, i[3] + by)

    def countersink(self, s, x, y, z, up):
        """Hole for an M3 countersunk screw with its head sunk 0.3 mm in the face at z."""
        p, k = self.p, (self.p["csk_d"] - self.p["screw_d"]) / 2
        cone = (cq.Workplane("XY").circle(p["csk_d"] / 2).workplane(offset=k).circle(p["screw_d"] / 2).loft()
                .union(cyl(0, 0, p["csk_d"], -1.3, 0)).union(cyl(0, 0, p["screw_d"], 0, 12)))
        if up:
            cone = cone.rotate((0, 0, 0), (1, 0, 0), 180)
        return s.cut(cone.translate((x, y, z - 0.3 if up else z + 0.3)))

    def terminal_openings(self):
        """Wire side of each terminal, open down to the split so the lid goes on from above."""
        reach = self.p["gap"] + self.p["wall"] + 1
        m, t = 0.4, sorted(self.s["terminals"], key=lambda c: c["x0"])
        for c in t:
            yield box(c["x0"] - m, c["x1"] + m, self.d - 1.5, self.d + reach, 0, c["mouth"])
        for a, b in zip(t, t[1:]):      # a rib thinner than 1.6 mm between two terminals would only break
            if b["x0"] - a["x1"] - 2 * m < 1.6:
                yield box(a["x1"], b["x0"], self.d + 0.1, self.d + reach, 0, a["mouth"])

    def usb_opening(self):
        """Room for the plastic body of the plug, not only for its metal end. Joined to the terminals beside it."""
        u, reach = self.s["usb"], self.p["gap"] + self.p["wall"] + 1
        w, h, y = u["w"] / 2, u["h"] / 2, (self.d + 0.1, self.d + reach)
        lo = max(c["x1"] for c in self.s["terminals"] if c["x1"] < u["x"])
        hi = min(c["x0"] for c in self.s["terminals"] if c["x0"] > u["x"])
        return box(u["x"] - w, u["x"] + w, *y, u["z"] - h, 1).union(box(lo, hi, *y, 0, u["z"] + h))

    def shelf(self, s):
        """The cables lie on this shelf and are tied down, so a pull never reaches the terminals."""
        p, y, z = self.p, self.outer[3], self.z_bot
        t = self.s["terminals"]
        edge = 5 + p["tie"][0] / 2 + p["tie_wall"]      # from a cable to the end of the shelf, past the outer slot
        x0 = min(min(q["x0"] - 1, q["cable"] - edge) for q in t)
        x1 = max(max(q["x1"] + 1, q["cable"] + edge) for q in t)
        e = box(x0, x1, y - 1, y + p["shelf"], z, z + p["ear_t"]).edges("|Z and >Y").fillet(4)
        s = s.union(e.cut(box(*self.grown(p["wall"] / 2), z - 1, z + 9)))
        for q in t:
            for k in (-1, 1):
                x, (sx, sy) = q["cable"] + k * 5, p["tie"]
                s = s.cut(box(x - sx / 2, x + sx / 2, y + p["shelf"] / 2 - sy / 2, y + p["shelf"] / 2 + sy / 2, z - 1, z + 9))
        return s

    def ears(self, s):
        p, (sl, sw) = self.p, self.p["slot"]
        y, z, o = self.d / 2, self.z_bot, self.outer
        for x0, x1, xs in ((o[0] - p["ear"], o[0] + 2, o[0] - p["ear"] / 2), (o[1] - 2, o[1] + p["ear"], o[1] + p["ear"] / 2)):
            e = box(x0, x1, y - p["ear_w"] / 2, y + p["ear_w"] / 2, z, z + p["ear_t"])
            e = e.edges("|Z and " + ("<X" if xs < 0 else ">X")).fillet(4)
            s = s.union(e.cut(box(*self.grown(p["wall"] / 2), z - 1, z + 9)))
            s = s.cut(cq.Workplane("XY").slot2D(sl + sw, sw, 90).extrude(p["ear_t"] + 2).translate((xs, y, z - 1)))
        return s

    # --- parts -------------------------------------------------------------
    def base(self):
        p = self.p
        s = self.slab(self.outer, self.z_bot, 0, p["corner"])
        s = s.faces("<Z").edges().chamfer(p["chamfer"])
        s = s.cut(self.slab(self.inner, self.z_floor, 1, self.r_in))
        s = self.shelf(self.ears(s))
        lip = self.slab(self.grown(p["lip_t"]), -0.5, p["lip_h"], self.r_in + p["lip_t"])
        s = s.union(lip.cut(self.slab(self.inner, -1, p["lip_h"] + 1, self.r_in)))
        for x, y, _ in self.holes:
            s = s.union(cyl(x, y, p["post_d"], self.z_floor - 0.5, -self.t))
        for c in self.terminal_openings():
            s = s.cut(c)
        s = s.cut(self.usb_opening())
        for x, y, _ in self.holes:
            s = self.countersink(s, x, y, self.z_bot, False)
        return s

    def lid(self):
        p, zc, zt = self.p, self.z_ceil, self.z_top
        s = self.slab(self.outer, p["seam"], zt, p["corner"])
        s = s.faces(">Z").edges().chamfer(p["chamfer"])
        s = s.cut(self.slab(self.inner, -1, zc, self.r_in))
        s = s.cut(self.slab(self.grown(p["lip_t"] + p["lip_c"]), -1, p["lip_h"] + p["lip_c"],
                            self.r_in + p["lip_t"] + p["lip_c"]))
        for x, y, _ in self.holes:
            s = s.union(cyl(x, y, p["post_d"], 0, zc + 0.5))
        for q in self.s["terminals"]:       # the posts stand close to the terminals
            s = s.cut(box(q["x0"] - 0.4, q["x1"] + 0.4, q["y0"] - 0.4, q["y1"] + 0.4, -1, q["h"] + 0.4))
        for l in self.s["leds"]:
            s = s.union(cyl(l["x"], l["y"], p["led_bore"] + 2 * p["led_wall"], l["z"] + p["led_gap"], zc + 0.5))
        for b in self.s["buttons"]:
            s = s.union(cyl(b["x"], b["y"], p["pin_bore"] + 2 * p["pin_wall"], b["z"] + p["pin_gap"], zc + 0.5))
        for c in self.terminal_openings():
            s = s.cut(c)
        s = s.cut(self.usb_opening())
        for x, y, _ in self.holes:
            s = s.cut(cyl(x, y, p["insert_d"], -1, p["insert_h"])).cut(cyl(x, y, 3.2, -1, self.screw_tip + 1))
        for l in self.s["leds"]:
            s = s.cut(cyl(l["x"], l["y"], p["led_bore"], 0, zt + 1))
        for b in self.s["buttons"]:
            s = s.cut(cyl(b["x"], b["y"], p["pin_bore"], 0, zt + 1))
            s = s.cut(cq.Workplane("XY").circle(p["pin_bore"] / 2).workplane(offset=0.8).circle(p["pin_bore"] / 2 + 0.8)
                      .loft().translate((b["x"], b["y"], zt - 0.79)))
        for h in self.s["windows"]:
            m = h["clear"]
            s = s.cut(box(h["x0"] - m, h["x1"] + m, h["y0"] - m, h["y1"] + m, zc - 1, zt + 1).edges("|Z").fillet(1))
        for q in self.lettering():
            s = s.cut(q)
        return s

    def lettering(self):
        z = self.z_top
        for t in self.s["labels"]:
            yield (cq.Workplane("XY").text(t["text"], t.get("size", self.p["text_size"]), self.p["text"] + 1, kind="bold",
                                           halign=t.get("align", "center"), valign="center")
                   .rotate((0, 0, 0), (0, 0, 1), t.get("rot", 0)).translate((t["x"], t["y"], z - self.p["text"])))

    def parts(self):
        return {"base": self.base(), "lid": self.lid()}


def load():
    return Case(json.loads((HERE / "board.json").read_text()))


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "out")
    out.mkdir(parents=True, exist_ok=True)
    c = load()
    parts, asm = c.parts(), cq.Assembly()
    for n, s in parts.items():
        cq.exporters.export(s, str(out / f"{NAME}-{n}.step"), opt={"write_pcurves": False})
        asm.add(s, name=n)
        # STL files lie the way they print: the lid on its top face
        flat = s if n == "base" else s.rotate((0, 0, 0), (1, 0, 0), 180)
        flat = flat.translate((0, 0, -flat.val().BoundingBox().zmin))
        cq.exporters.export(flat, str(out / f"{NAME}-{n}.stl"), tolerance=0.03, angularTolerance=0.15)
    asm.export(str(out / f"{NAME}-case.step"), write_pcurves=False)
    o, e = c.outer, c.p["ear"]
    print(f"{o[1]-o[0]:.1f} x {o[3]-o[2]:.1f} x {c.z_top-c.z_bot:.1f} mm, {o[1]-o[0]+2*e:.1f} x {o[3]-o[2]+c.p['shelf']:.1f} mm with the ears and the shelf")


if __name__ == "__main__":
    main()
