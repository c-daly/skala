# Skala · removable canopy fit set

[Download STLs, STEP files, views and checks](../../cad/review/canopy/skala-canopy-fit.zip) · [Print the insert trial first](../../cad/review/canopy/stl/insert_trial.stl) · [Lengthwise battery installation](lengthwise-batteries.md)

December 14, 2026 · First physical fit pending. The upper deck underside stays at 75 mm. The Pi stays on the centered R2 plate with USB facing robot left. The bridge occupies the central roof opening. The front returns are cut back for the camera and the rear stays open below the grille for both battery packs.

![Front three-quarter view from the exported prints](../../cad/review/canopy/lengthwise-canopy-front-quarter.png)

## Print order

Use the binary STL files in millimetres at 100% with the supplied bed orientations. The ZIP contains ten distinct STLs. Print eleven installed pieces plus one test piece. Do not slice installed.step. That assembly shows the shell parts in robot coordinates without hardware.

| File stem | Copies | Placement |
| --- | ---: | --- |
| insert_trial | 1 | Test the actual insert, pilot fit and removal torque before committing to the beams. |
| beam_left, beam_right | 1 each | Replace the two plain lengthwise deck frames. Four new blind holes face outward per beam. |
| rear_arm | 2 | Tall end outboard, two insert holes in the end. |
| front_arm | 2 | Short end outboard, one insert hole in the end. |
| front_grille | 1 | Uprights below the front opening, feet pointing toward the camera. |
| cover_left, cover_right | 1 each | Left has the Pi opening. Print each separately with the broad outside face down. |
| fender_left, fender_right | 1 each | Sloped ends over the tracks. The longer extension goes aft. |

Keep the sled, drive tray, four 40 mm posts and existing deck hardware from the lengthwise set. Leave out the older shell brackets. Print in black. The shallow channel along each outer face accepts red paint after fitting. No raised lettering or separate decorative nose extension is included.

The covers occupy 202.25 × 96 mm on the bed and rise 115.65 mm. Center the long axis on the 210 mm working area. A 5 mm brim on both ends would exceed that area. Check the first layer, diagonal vent bridges, front returns, arm bores and beam recesses in the slicer. A geometric layer check at 0.2 mm found no separate islands starting in air. It cannot predict bridging or warping.

## Hardware added for the shell

**Change two existing LiDAR screws before fitting the covers.** The roof leaves 2 mm over the two rear P12 rail joints (X=−20, Y=±64 mm). A regular 3 mm socket head on a 0.5 mm washer fouls the roof by 1.5 mm. Substitute two [NBK SECS-M3-16](https://www.nbk1560.com/en-US/products/specialscrew/nedzicom/lowsmallheadscrew/SECS/SECS-M3/SECS-M3-16/) or equivalent M3×16 screws with a flat bearing face, Ø6 × 0.8 mm head and No. 1 cross recess. Retain the washers and nylocs. The CAD gap is 0.7 mm through both cover movements. Keep the two front top screws and all four P6 foot screws as ordinary M3×16 socket heads.

| Location | Count and stack |
| --- | --- |
| Arm flanges to beams | 8 M3×10 socket screws, each with one 0.5 mm washer through a 5 mm flange into a beam insert. |
| Lower cover and fender joints | 4 M3×12 socket screws, each with one 0.5 mm washer through 3 mm of fender and 3 mm of cover into an arm insert. |
| Upper cover joints | 2 M3×8 socket screws, each with one 0.5 mm washer through a 3 mm cover into the tall arm. |
| Front grille to chassis | 2 M3×16 socket screws, four 0.5 mm washers, two M3 nylocs. Each screw passes down through a 4 mm foot and the 6 mm chassis. |
| Threaded seats | 14 short M3 heat-set inserts for the robot plus a spare for the trial. All washers above are Ø7 × Ø3.2 × 0.5 mm. |

The model assumes a **4.0 mm pilot, 7.5 mm deep** and a short insert about 4 mm long. Check the insert maker's pilot requirement. The screw tips enter the pockets 4.5 mm or 5.5 mm. Test the insert flush in the coupon with a washer and representative stack. Check for splitting, rotation, a blocked thread or bottoming. If the pilot needs changing, adjust PILOT in cad/print_lengthwise_shell.py and regenerate before printing the frames. The coupon prints with a horizontal bore. Also check a beam bore because its opening faces the bed.

## Assembly

1. Disconnect both packs, remove them and support the main deck. Left and right are as seen looking toward the camera. X increases toward the camera. Z starts at the chassis top. Fit all inserts with the plastic parts off the robot. There are four per beam, two per rear arm and one per front arm.
2. Fit the replacement frames using the lengthwise guide. The tie hole is aft. The lower frame holes and deck holes match the plain frames. The upper beam receives the tall arm at X=−84 and the short arm at X=−32 on each side. The two flange screws per arm sit 9 mm either side of that center, at Z=69. Put the flat base of each arm down. Attach the arms with M3×10 sets before installing any covers. Fasten the [P11 feet to P6](Skala-P6-Bridge-Fit.pdf) with P6 lifted off. The short arms block driver access from below. Lower the deck and check seating. The rear screw heads have 0.5 mm nominal clearance over the short arms.
3. Seat the front grille on the chassis at X=+64, Y=±56. Fit the M3×16 sets from above before closing the upper shell. Check the stepped legs over the front foot fasteners, the PCA9685 wiring and the camera ribbon. Verify the installed camera can turn without contact.
4. Center the camera facing forward. Unplug leads passing through the shell. Start each cover 4 mm forward of its final position. Move it horizontally inward until the center seam lines up with the robot center, then slide it 4 mm aft. The halves leave a nominal 0.7 mm center gap. Do not pull a warped cover into position with the screws.
5. Start the upper rear M3×8 loosely. Place the matching fender outside the lower edge and install both M3×12 sets through it. Tighten the three screws evenly. Repeat on the other side. Hand-turn the tracks and check the full run including any loose links. The nominal fender gap is 5.59 mm at Z=66 above the modeled link maximum of 60.41 mm.
6. Refit the packs and reconnect leads. Confirm access to both cutoffs, battery switches, plugs and straps. For cover removal disconnect power, unplug external leads, park the camera, remove the fender and upper screw, slide the half 4 mm forward, then draw it straight out to the side. Remove a half to reach straps when needed. Each disconnected, unstrapped pack lifts about 3.5 mm before sliding aft.

![Rear battery exit and left side opening](../../cad/review/canopy/lengthwise-canopy-rear-left.png)

## Check before running

The supplied views use the STL geometry. Fasteners, fan, cables and several connector bodies are omitted. Board and battery representations are simplified. Check the actual fan intake and exhaust, microphone openings, loaded temperature, connector reach, track flex, fastener retention, camera sweep and live image corners on the assembled robot. Verify that the LiDAR scan stays clear. Keep the shell off if there is rubbing, binding or restricted cooling.

The CAD audit includes STL volume and closure, STEP readback, static clearances, rear withdrawal volumes, bare shell removal with the camera parked, new screw access and a sampled 66° × 41° view at 304 poses. The view model uses a 4 mm aperture, 300 mm range, pan −90° to +90° in 10° steps and tilt −45° to +30° in 5° steps. These checks cover the new parts and do not certify optical calibration or physical fit.

Rebuild from the Skala checkout with `.venv/bin/python cad/print_lengthwise_shell.py`, then `.venv/bin/python cad/check_lengthwise_shell.py`. Run `.venv/bin/python cad/render_canopy_fit.py` with Mitsuba 3.9.1 available to regenerate views. See parts.json for print dimensions and checks.json for the STL hashes.
