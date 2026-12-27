# Case for the LEAF inverter bridge v1.0

84 x 61 x 26 mm, or 110 x 72 mm with the mounting ears and the cable shelf. Not printed yet: print the base first and lay the board in it before you print the lid.

![Exploded view](../docs/images/case-open.png)

![The lid from above](../docs/images/case-top.png)

## Print

| Part | File | Plastic |
|---|---|---|
| Base | [`stl/leaf-bridge-base.stl`](stl/leaf-bridge-base.stl) | 23 cm³ |
| Lid | [`stl/leaf-bridge-lid.stl`](stl/leaf-bridge-lid.stl) | 22 cm³ |

- The files lie the way they print, the lid on its top face. No supports are needed.
- 0.4 mm nozzle, 0.2 mm layers, 4 walls, 30 % infill.
- ASA or ABS for a car. Not PLA, because it goes soft in a parked car. No carbon-filled or metal-filled plastic, because the Wi-Fi antenna is inside.
- The letters are 0.5 mm deep. Fill them with paint, or change the filament colour after the second layer of the lid.

## Assemble

You need four M3 x 16 countersunk screws and four M3 heat-set inserts for a 4 mm hole, up to 6 mm long.

1. Melt the inserts into the four posts inside the lid, from below.
2. Lay the board in the base and put the lid on.
3. Fit the screws from below. They hold the base, the board and the lid together. Tighten by hand only.
4. Push the wires into the terminals. Lay each cable on the shelf and pull a cable tie, up to 4.5 mm wide, through the two slots beside it, so that a pull on the cable does not reach the terminal.
5. Fix the case by its ears with M4 screws or cable ties. Keep the edge with the two lights, where the antenna is, away from metal.

The TERM switches are set through the opening in the lid with a thin plastic or wooden stick. RESET and BOOT are pressed with the same stick, up to 2.5 mm thick.

The case keeps fingers and loose wires off the board. It is **not** sealed against water, so it belongs inside the cabin.

## Changed after the FreeCAD check

The wall outside the cable-tie slot at the 12V IN cable was only 0.6 mm thick, and a tight tie could have torn it out. The shelf is now 2 mm longer there. If you printed the first base, use the tie gently at that corner or print the new base. The lid is the same.

![The cable shelf before and now](../docs/images/case-tie-wall.png)

## Change

### In FreeCAD

[`freecad/leaf-bridge-case.FCStd`](freecad/leaf-bridge-case.FCStd) holds the case with the board inside. Open the table **Sizes (change these)** to change the wall at the cable tie, then recompute. The rest of the case is the first version as a plain solid, which you can cut and add to. To print a changed part, select it and choose File > Export.

![The case in FreeCAD](../docs/images/case-freecad.png)

Checked in FreeCAD 1.1.3, apart from the script's own checks: every part is one closed solid, no part of the case touches the board, the screw holes line up, and a full-size USB-C plug, the wires and a 2.5 mm stick reach where they should. FreeCAD and CadQuery use the same geometry engine, so this does not replace a test print. Nothing has been printed yet.

### In Python

The script gives the same shape. It is written in Python with [CadQuery](https://cadquery.readthedocs.io). `source/board.json` holds the measurements of the board and `source/case.py` the shape.

```sh
pip install cadquery trimesh manifold3d shapely scipy networkx pyvista pillow
source/all.sh out
```

This makes the STL and STEP files, compares them with `../fab/board.step` and draws the pictures (these need `xvfb-run`). If you move a part on the board, export `board.step` again, correct `board.json` and run it once more.

`step/leaf-bridge-case.step` holds both parts in place, for other CAD programs.
