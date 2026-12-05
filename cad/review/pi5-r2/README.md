# Pi 5 centered adapter R2 — 2026-12-02

Use **pi5_adapter_centered_r2.stl** for this revision. The prior tabbed candidate
and `centered-review-only.stl` are superseded and must not be used for this fit.

The Pi PCB is centered in both axes on the plate. Four Ø2.7 mm holes fasten
the Pi, and four separate Ø3.4 mm holes fasten the plate to lower standoffs.
There are **eight small holes plus one large central window**. Mid-height
sectioning of the exported STL checks all eight hole centres and diameters;
this is not merely a count of the hole operations in the generator.

## What changed

Relative to the failed tabbed plate, the outline and Pi holes are unchanged.
Only the four lower holes move: each row moves **8 mm toward the plate centre**.
Their row separation is now **96 mm**, not 112 mm. This restores the holes to
an inner row of the deck grid. Do not reuse the former ±56 mm placements.

The original rectangular P10 plate also needs replacement: moving only its Pi
holes causes two pairs of bores to merge. That rejected centering-only model
is retained separately as evidence, not a print release.

## Assembly

See **assembly-preview.png** for the part placed over the actual exported main
deck. Robot X points forward; Y left; USB sockets face +Y.

1. Reuse the main deck. Move its four 12 mm Pi-platform standoffs to these grid
   holes: **(−8,−48), (−8,+48), (+16,−48), (+16,+48) mm** in robot coordinates.
   They form a **24 × 96 mm rectangle**; both axes follow the existing 8 mm grid.
2. Attach the adapter through its four larger holes using the existing M3
   adapter fasteners and washers. The plate's short tabs are still present,
   but the new holes sit nearer their roots.
3. Reuse the 6 mm Pi spacers and M2.5 fasteners at the four smaller holes.
   Fit USB sockets toward +Y. The board must be centered, not aligned by its
   mounting-pattern centre. Never fasten the PCB directly against the plastic.
4. Check that all four adapter screws are reachable with the board installed.
   Unplug USB accessories if they occupy the screwdriver path.

Print one in black, flat face down as exported, at 100% scale, without supports.
The plate remains 64 × 128 × 3 mm. Use the established PLA print profile.

## Verification and limits

`validation.json` records CAD and exported-mesh checks. All four lower fixing
centres are **5.5 mm beyond the PCB edge**, leaving **2.5 mm clearance** from
the bare PCB to a 6 mm-diameter vertical tool envelope. Separate holes have
supported washer/spacer landings. The modeled deck has material and matching
bores at all four locations; zero overlap with a bore alone is not treated as
proof of support. Retained LiDAR geometry and OpenCR adapter are checked.

The outward-row candidate failed physical placement. R2 uses the next inward
rows in the repository's deck; physical installation of R2 remains untested.
Cooler, HAT seating, shell, cable plugs, inserted USB devices and load strength
remain unqualified. Centering recovers 10 mm on the USB side but does not
guarantee clearance for every dongle. No new main deck or shell is required by
this CAD change.

Regenerate from repository root:

```sh
.venv/bin/python cad/pi5_adapter.py
.venv/bin/python cad/preview_pi5_r2.py
```

The STEP print part is equivalent geometry. `installed.step` is assembly
reference geometry, not a printable part.
