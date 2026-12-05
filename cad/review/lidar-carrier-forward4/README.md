# LiDAR carrier — suspension shifted forward 4 mm

**Superseded: physical cable fit failed.** Use the forward20 fit revision.
The 4 mm shift still obstructed the cables; retained here for traceability.

Fit candidate for the reported USB plug conflict with the two carrier columns.

- Print `lidar_interface_carrier_forward4.stl` flat: 28 × 60 × 3 mm.
- Its mating part is `lidar_bridge_forward4.stl`: 116 × 136 × 4 mm.
- Both suspension holes move from robot X=−44 to X=−40 mm; Y=±24 mm,
  Ø2.7 mm and 48 mm spacing are retained. Reuse the 15 mm columns and hardware.
- Carrier outline, slots, scanner holes and other bridge geometry are retained.
- The revised carrier does not align with the original upper plate. Use the
  matching revised plate or transfer the new hole positions accurately to the
  existing plate; do not force or lean the columns.
- This is not a finished insulating PCB cradle. Actual PCB retention, plugged-in
  clearance and cable removal space remain physical fit checks.

Both exported STLs pass the repository's closed-single-solid and mesh/CAD
volume checks. Nominal upper washer/scanner-column solids do not intersect;
conservative radial-envelope clearance is 0.747 mm. The 4 mm offset avoids the
closer scanner mounts encountered by a larger forward shift. No measured USB
plug envelope is available, so cable clearance is not claimed as verified.

`preview.png` shows the actual exported STL top faces, with relocated holes
ringed in orange. Generate with `.venv/bin/python cad/lidar_carrier_forward.py`.
Original print files remain unchanged.
