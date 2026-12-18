# Lengthwise battery fit for Skala

Updated 2026-12-14. This is a **bench fit trial**. Follow [assembly step 6.1](assembly-v2.md#61-build-the-battery-bay) for the hole numbers and [the parts list](bom-v2.md#battery-bay-and-deck-fasteners) for screw examples. The retained P5 chassis, P6 deck, track brackets, camera base and PCA9685 plate keep their mounting locations. The P6 underside stays 75 mm above the chassis, 15 mm higher than the original columns. Two side frames replace all four of those columns.

The TalentCell sits low with its USB-C end facing rearward. The 3S pack sits above it with its leads also facing rearward. Both cases can lift over their low rear stops and slide straight back in CAD. The two side frames attach through the existing hole grid, leaving the chassis and deck intact. The complete cable path, retention under motion, strength, power and actual pack fit remain unverified.

![Rear exit, support layout and strap threading](figures/lengthwise-batteries.png)

## Print set

For the enclosed build, print the two replacement beams in the [canopy fit set](canopy-fit.md) instead of the left and right frames below. Use the same sled, tray and four tray posts.

Print at 100% in millimetres. Keep the exported bed orientation. Five STL files make eight pieces. Print the post four times and each other file once. Use the [assembled STEP](../../cad/review/lengthwise-batteries/layout.step) for inspection only. It contains separate bodies for the two cases, the two decks, frames, mounts, hardware envelopes and nominal straps. Hide the P6 deck to inspect the tray. The electronics, wiring, track modules and webbing closures are omitted from this view.

| Part | Qty | Size on bed, mm | Files |
| --- | ---: | --- | --- |
| TalentCell sled | 1 | 172 × 100 × 10 | [STL](../../cad/review/lengthwise-batteries/stl/talentcell_sled.stl) · [STEP](../../cad/review/lengthwise-batteries/step/talentcell_sled.step) |
| Drive tray | 1 | 120 × 108 × 9 | [STL](../../cad/review/lengthwise-batteries/stl/drive_tray.stl) · [STEP](../../cad/review/lengthwise-batteries/step/drive_tray.step) |
| Tray post | 4 | 7 × 7 × 40 | [STL](../../cad/review/lengthwise-batteries/stl/tray_post_40mm.stl) · [STEP](../../cad/review/lengthwise-batteries/step/tray_post_40mm.step) |
| Left frame | 1 | 161.5 × 75 × 15.5 | [STL](../../cad/review/lengthwise-batteries/stl/deck_frame_left.stl) · [STEP](../../cad/review/lengthwise-batteries/step/deck_frame_left.step) |
| Right frame | 1 | 161.5 × 75 × 15.5 | [STL](../../cad/review/lengthwise-batteries/stl/deck_frame_right.stl) · [STEP](../../cad/review/lengthwise-batteries/step/deck_frame_right.step) |

Print one post first. Pass an M3 screw through it, align its flats with the chassis and check both forward positions against the installed track feet. The modeled minimum gap is **0.5 mm**. Check that the post and washer sit flat. The frame feet also have only 0.5 mm to the brackets. Check the slicer preview for the 9 mm bridges at the two Pi screw recesses in each frame. Deburr holes, strap edges and countersinks. Keep the matching parts together. The old rails, 36 mm spacers and crosswise tray use different interfaces.

![Chassis holes, strap paths and frame orientation](figures/lengthwise-mounts.png)

## Installation and hardware

All coordinates below are mm from the chassis center. X increases toward the camera, Y to the robot's left and Z upward from the top face of P5. For example, X=−64 and Y=±48 means two mounting points 96 mm apart. Disconnect USB and both supplies. Take out the packs and lift off P6, supporting the deck while removing any old 60 mm columns. Prove each fit with empty parts or dimensioned dummy blocks first.

**Use metal screws for the printed supports and straps for the packs.** A2 stainless is recommended. The 31 M3×0.5 screws take 53 flat washers (Ø7 × Ø3.2 × 0.5 mm) and 31 metal nylocs (5.5 mm across flats, 4 mm high). Count nine [M3×16 flat countersunk screws](https://spaenaur.com/products/373-259) separately from the eight M3×16, four M3×55 and ten M3×20 socket caps. The 16 mm flat-head length includes the head. Measure the socket caps from under the head.

![P5 mounting grid and cross-section of the flush sled joint](figures/v2-battery-sled.svg)

1. **Fasten the empty sled.** Face the countersinks up and the two low stops rearward. The rear overhang is 46 mm. Use X=−88 and −64 with Y=−32, 0, +32, and X=+8 with Y=−24, 0, +24. Fit nine **M3×16 metal flat-head machine screws**, 90° and Ø6.4 mm maximum, from above through the 4 mm sled and 6 mm chassis. Each gets one washer and one nyloc below P5. No washer goes under the head. Snug evenly by hand. If a straightedge catches on any head, correct the fit before loading. Thread the front strap through both large P5 windows with the return under the chassis. Pass the rear strap under the exposed sled only. Cover all nine flush or recessed heads with the 1 mm pad. Keep the straps clear of the screw tips.
2. **Add the drive tray.** The divided end faces aft. Pre-thread both straps. Insert four M3×55 screws from below at X=−64 and +32, Y=±48 through a washer, chassis, 40 mm post and 3 mm tray ear. Place a washer and nyloc on each ear. The posts stand directly on the chassis, clear of the lower sled. Check the real controller terminals and wire exits beneath the front of the tray.
3. **Install the side frames.** The wide top beams extend inboard, with two clearance pockets on each outboard top edge. The upright with the round tie hole goes at the rear. Start outside the tray ears. Slide the feet in above the bracket screws, then lower them onto P5. A straight drop from above hits the front tray ear. At X=−88, −80, +40 and +56, Y=±48, use eight M3×16 socket screws from above through washer, 4 mm foot, chassis, washer and nyloc. Check tool access with the actual track hardware.
4. **Check the two packs separately.** Allow 1 mm of non-slip, non-abrasive padding under each pack and two 10 mm wide straps per pack, each up to 1.5 mm thick. The lower straps run at X=−117 and −7 through the sled slots. The rear one is nominally 24 mm from the USB-C end. Check that it cannot press the side button or cover the display. The upper straps run at X=−51 and +11 through the tray slots. Keep thick overlaps and buckles out of the gaps between decks. Verify the 3S balance lead stays free, and check USB-C plug access, strain relief and cable bends. The cases must sit without squeezing or rocking.
5. **Refit P6.** Remove the packs for tool work. Use the existing holes at X=−72, −48, −16, +8 and +24, Y=±40. Each of ten M3×20 socket screws goes down through one washer, the 4 mm deck and the 10 mm beam, then a second washer and nyloc below. Finish the underside work and fasten P6 before refitting the Pi and IMU plates, which obstruct a straight hex key. Recheck camera sweep, ribbon, motor leads, LiDAR and shell clearance with the deck seated.
6. **Test removal.** Strap both disconnected packs in place. Release only the pack under test. Keeping it level, lift about 3.5 mm over its rear stop and draw it rearward. Repeat with the other pack installed. Confirm that neither strap, lead nor case reaches a track. The two extraction checks in CAD use straight translations and omit cable bends and closures. Record fit, any contact, deflection, restraint and access before considering mobile tests.

![The three socket-cap joints through the drive tray, frame feet and upper deck](figures/v2-battery-supports.svg)

The checks use a 3 mm socket head. The nominal thread projection beyond each nut is 1 mm for the socket screws and 1.5 mm for a flush sled screw. Recessing the flat head increases the projection below P5. Check that all screws engage the nylon ring, that no metal can touch the cases and that the underside clears the ground.

## What was checked

The [CAD program](../../cad/lengthwise_batteries.py) checks the imported P5 and P6 solids, both track carriers, four fixed brackets, the pan base, the PCA9685 trial plate and spacers, and underside head clearance at the board and LiDAR mounting points. It tests 31 screw paths, washer landing surfaces, nut envelopes, local tool clearances, four strap loops, both pack envelopes, two extraction sweeps and straight rear cable exits. It also checks closed single-solid STL meshes and the dimensions and volume of each STEP readback. Reproduce from the Skala checkout with `.venv/bin/python cad/lengthwise_batteries.py`.

| Dimension | Model assumption or result |
| --- | --- |
| TalentCell PB030201-35 | 162 × 84 × 28.7, X=−141..+21. Case extends 41 mm behind the chassis and the sled extends 46 mm. Its rear edge is 6 mm inside the track carrier’s rear extent. The plug can extend farther. |
| Drive pack | 105 × 32.2 × 23.5 nominal, also checked as 107 × 34.2 × 25.5. The highest checked bare case reaches Z=69.5, leaving 5.5 mm below P6. |
| Bare case gaps with 1 mm pads | 6.3 mm over the TalentCell and 7.5 mm over the nominal drive pack. Straps, closures and deflection use part of these gaps. |
| Rear exits | A 45 mm straight corridor spanning the short end of the TalentCell at Z=10..28 and a 20 × 14 mm corridor behind the 3S case. Measure the actual plugs and cable routing. |

These dimensions use the project’s nominal pack sizes. The upper strap envelopes use the taller test case, so they sit 2 mm above the nominal one in the STEP. The assembled STEP represents fasteners and straps by their clearance envelopes. A CAD pass establishes geometric fit under the stated assumptions. Print accuracy, live wiring, loaded stiffness, vibration and battery retention require physical checks.
