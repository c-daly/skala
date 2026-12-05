# Centered Pi 5 adapter — fit candidate, 2026-12-02

**WITHDRAWN — physical fit failed, 2026-12-02.** The Pi screw holes reportedly
align, but the proposed lower standoff locations extend beyond the available
holes on the assembled deck. Do not print this candidate or relocate standoffs
using the instructions below. They are retained as the attempted design record.
The CAD checks used a 164 × 120 mm deck model and do not establish that it
matches the printed assembly. Resolve that discrepancy before another revision.

The previous P10 plate centers the mounting-hole rectangle, leaving the PCB
10 mm toward the USB side. The PCB covers the two lower attachment screws on
that side. Matching board-hole pitch did not establish serviceable assembly.

This candidate replaces **only the small Pi adapter**. Retain the main deck,
OpenCR plate and LiDAR bridge. Move the four existing 12 mm adapter standoffs
to the new deck grid locations; retain the 6 mm board spacers and M2.5 board
fixings. The board moves 10 mm away from the USB side, keeping its orientation.
Four exposed tabs carry the adapter fixings outside the PCB outline.

Files: `pi5_adapter_centered.stl` (flat, bed-ready), corresponding STEP,
`installed.step` (assembly reference, not a print), and `validation.json`.
`preview.png` shows the exported STL from above and the centered PCB outline.
Regenerate with `.venv/bin/python cad/pi5_adapter.py` from the repository root.

| Interface | Robot X positions | Robot Y positions |
| --- | --- | --- |
| Adapter standoffs, existing 8 mm deck grid | −8, +16 mm | −56, +56 mm |
| Pi board spacers | −8.5, +40.5 mm | −39, +19 mm |

All combinations are used. Robot X points forward, Y left. The USB sockets
face +Y. The adapter centre remains X=16, Y=0. Do not reuse the old four
standoff positions. The asymmetric tab positions avoid the LiDAR bridge feet.

Original, withdrawn print instructions: print one in black, flat face down, without supports. Use the established PLA
profile; 0.2 mm layers and four perimeters are a reasonable first-fit starting
point. Overall envelope: 64 × 128 × 3 mm. Do not scale the STL to fix fit.

Checks cover existing deck holes, supported washer/spacer landings, PCB
centering, 6 mm diameter vertical screwdriver paths to all adapter screws,
and collisions with the retained OpenCR adapter and sensor geometry. An old
geometry check reproduces the two blocked screws. Exported STL must be one
closed solid. This does not qualify the cooler, HAT seating, inserted USB
devices, shell, mechanical loading or printed fit.

Before accepting the part: verify four standoff locations, fit the Pi on its
spacers, and confirm all four adapter screws can be reached with the Pi still
installed. Remove USB accessories if they occupy a screwdriver path. Check
actual USB projections against the intended shell: recentering recovers 10 mm,
but does not guarantee every USB stick fits. The larger tabs need a shell
clearance check. The cooler remains undecided. Do not revise the main deck or
print a new shell based solely on this candidate.
