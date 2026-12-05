# LiDAR carrier — forward20 fit revision

Replaces the forward4 revision, which still obstructed the cables during
physical fitting. The cables are stiff: allow a straight plug exit and relaxed
bend rather than forcing them around a column or loading the PCB sockets.

Print `lidar_interface_carrier_forward20.stl` and the matching
`lidar_bridge_forward20.stl`. The carrier retains its original support area
and adds two mounting tabs; its overall bounds are 38 × 60 × 3 mm.
The bridge remains 116 × 136 × 4 mm.

Both suspension holes are now at robot X=−24, Y=±24 mm, 20 mm forward of the
original and 16 mm beyond forward4. Hole diameter remains 2.7 mm and spacing
48 mm. Reuse the 15 mm columns and existing fasteners. Both mating parts must
have the revised pattern; do not fit this carrier against the original holes.

Both exported meshes pass closed-single-solid and CAD-volume checks.
Upper washer/scanner-column envelopes have 4.306 mm conservative clearance.
The preview is generated from the exported STL triangles. Generate with
`.venv/bin/python cad/lidar_carrier_forward20.py`.

Physical plug insertion/removal and cable bend clearance remain unverified.
The 15 mm vertical gap is unchanged. This revision moves the suspension;
board-specific insulating supports, retention and strain relief are still
required. Do not interpret this as a completed PCB cradle.
