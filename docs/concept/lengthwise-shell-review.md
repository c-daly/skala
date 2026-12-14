# Skala shell review · 14 December 2026

[Four views from the same assembly](lengthwise-shell-cad-review.png) · [Render source](../../cad/lengthwise_shell_views.py)

## Enclosed appearance study

[Front three-quarter](lengthwise-canopy-front-quarter.png) · [Rear three-quarter](lengthwise-canopy-rear-left.png) · [Front](lengthwise-canopy-front.png) · [Rear](lengthwise-canopy-rear.png) · [Left](lengthwise-canopy-left.png)

The [enclosure model](../../cad/lengthwise_canopy.py) replaces the provisional side panels and arms in the CAD sheet. It retains the underlying assembly. Vented shoulders meet the roof around the LiDAR pillars. The rear grille ends above the two withdrawal paths. The left opening aligns with the Pi's USB edge. Each concept part is checked against the bounding boxes of the retained meshes at rest and the combined lift and rear withdrawal volumes. The fender underside is at Z=65 above the highest modeled track link at Z≈60.41. These are static checks.

The cheeks, fenders, nose extension, screw heads and trim are appearance geometry. The pieces still need joints, fabrication details and a motion check. The prior open-frame studio images show only the preliminary side-panel trial.

The [studio renderer](../../cad/render_lengthwise_studio.py) uses Mitsuba 3.9.1. Run `.venv/bin/python cad/render_lengthwise_studio.py` with Mitsuba available. The black finishes, brushed metal appearance and red trim are visual choices. The studio views omit the diagram's USB edge marker. The simplified green boards and plain battery cases do not establish connector locations.

The earlier generated front, rear, three-quarter and service illustrations are styling sketches only. Disregard their electronics placement, pack proportions, track profile and mounting details. In particular, the rear-facing Pi ports in the sketches are incorrect.

The [R2 adapter](../../cad/pi5_adapter.py) is centered at X=16, Y=0. Its bottom is at Z=91 on the raised deck. The Pi PCB underside is at Z=100. The red line marks the USB edge at Y=+42.5, facing robot left. The rear-facing USB-C end belongs to the lower TalentCell. The OpenRB also has a rear-facing USB-C connection. See the [assembly instructions](../assembly/assembly-v2.md).

The [lengthwise layout](../assembly/lengthwise-batteries.md) is a bench trial. The drawing uses nominal pack sizes, simplified straps, sprockets and hardware, an illustrative A1, and the reported flush camera modification. It shows proposed vented side panels and arm volumes only. The deck, sensor bridge and camera remain independent of the panels.

## Open items

- Verify against the assembled robot with left, rear and front photos, including a view of the Pi and HAT with the cover removed. Confirm the physical cradle offset and the board and cable orientations.
- Establish the Argon cooler envelope, fan inlet, exhaust and plugged cable bends. The CAD view omits the cooler, connector bodies, wiring, PCA9685 board and LiDAR interface PCB. Its side opening alone cannot establish plug access.
- Detail the roof, cheeks, panel joints and inserts. Check panel removal, camera motion and field of view, LiDAR scan plane, cooling and battery extraction before releasing shell geometry.

Rebuild from the repository root with `.venv/bin/python cad/lengthwise_shell_views.py`. The render uses the local lengthwise battery CAD source.
