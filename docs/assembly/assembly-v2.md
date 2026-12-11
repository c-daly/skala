# Skala assembly v2

Updated 2026-12-09. Build this revision with the Pi 5, OpenRB-150, separate Adafruit BNO085 and an LM2596 buck converter for the camera servos. Jump to [install and wire the LM2596](#111-install-the-lm2596-buck-converter) or [connect actuator power](#112-connect-actuator-power). Use the [v2 parts list](bom-v2.md) to sort hardware.

![Complete v2 mechanical assembly from the front right, with labeled tracks, camera head, rear board mounts, Pi and LiDAR](figures/v2-complete.svg)

The overview shows the assembled geometry for steps 1–10 with the deck seated. The [deck-off LM2596 placement drawing](figures/v2-lm2596-placement.svg) shows the lower chassis behind the camera base and the short pan lead running straight back toward the converter. Leave the deck removable until step 12.

**Resuming the partly assembled robot:** the lower tracks have been reported to turn by hand. Check the installed fasteners and retention in steps 2–6; an already sound assembly can stay together. Start the upper deck at [step 7](#7-prepare-the-upper-deck). If the pan lead projects from the nose, swap the fixed P13 base using [step 10.1](#101-fix-the-pan-servo-and-base). The OpenRB board fastener and power tray still need a physical fit check.

## 0. Print the small fit article first

Use these current S0 files, already oriented on the print bed. Do not use the older arm STLs in `cad/out`.

Use `uv run cad/build.py` for the lower fit articles. Match P3 to its retained STEP and the P8 cap to the three rear pilot holes. The active upper parts have their own downloads in steps 7–10.

| File | Bed footprint and height | Print order |
| --- | --- | --- |
| F1 Motor fit coupon — [motor_fit_coupon_s1.stl](../../cad/out/stl/motor_fit_coupon_s1.stl) | 70 × 55.3 × 43 mm | One first; includes the actual motor pocket, selected screw holes and widened lead exits |
| F2 Bearing fit coupon — [bearing_fit_coupon_s1.stl](../../cad/out/stl/bearing_fit_coupon_s1.stl) | 125 × 33.5 × 6 mm | Retain the existing sample; no repeat sample print is required for the 19.3 mm hub trial |
| P1 Track carrier — [track_carrier_s1.stl](../../cad/out/stl/track_carrier_s1.stl) | 183.35 × 183.35 × 43 mm | One after F1 passes; already turned 45°. Resolve the separate hub fit before duplicating modules |
| P2 Fixed bracket — [fixed_bracket_s1.stl](../../cad/out/stl/fixed_bracket_s1.stl) | 38 × 36 × 32 mm | Two for the first module; supplied lying on its broad side |
| P3 Tip hub — [tip_hub_p0.stl](../../cad/out/stl/tip_hub_p0.stl) | Ø30 × 21.5 mm | Revised hub with three rear pilot holes; wheel flange down, open bearing cavity up |
| P8 Idler bearing cap — [idler_bearing_cap_s1.stl](../../cad/out/stl/idler_bearing_cap_s1.stl) | Ø30 × 2 mm | One per revised hub; supplied countersinks down, shallow bearing relief up; no supports; check complete stack before duplication |
| P7 Drive-lead restraint — [drive_lead_restraint_s1.stl](../../cad/out/stl/drive_lead_restraint_s1.stl) | 24 × 44 × 12 mm | One for the first module's chassis connection; supplied lying on its broad side |

For a 0.4 mm nozzle, use PLA/PLA+, 0.20 mm layers, six walls, six top/bottom layers and 40% gyroid infill. Start at 215°C nozzle / 60°C bed, 45 mm/s outer walls, 60 mm/s inner walls and 25 mm/s first layer; use the filament maker's temperature range if 215°C falls outside it. Open the enclosure door and use the PLA cooling profile. Add a 5 mm brim. Enable removable build-plate supports beneath the motor coupon/carrier's side-window roofs; P2, P3, P7 and P8 need no supports in the supplied orientations. Do not rotate these files onto a different face.

Remove supports and burrs completely. Check F1 Motor fit coupon with the **actual motor and terminated lead**, following step 2: the case seats without force, all four screws seat, and the lead follows the R12 bend without a trapped wire. F1 intentionally omits the idler and chassis pads. Retain F1 until the first full module passes; it is not installed on the robot.

F2 is a separate bearing-fit sample, not a robot component. Its CAD includes labels, but they were not visible on the printed sample. Do not require another sample solely to recover those labels. Print the revised P3 at 100% scale with the same material, layer height, wall settings and hole/XY compensation used for that sample; keep the flange on the bed and leave supports off inside the bearing bore. Record those settings with the full-hub result.

Identify the printed hub, bearing and spacers using step 3 before the bearing/clamp check: the original 608 hub and large pivot spacer are not the current idler parts. Reuse only matching parts that pass the check. A failed fit is resolved on the coupon or hub before printing another carrier. Confirm the revised motor coupon has material under the motor and that the actual case still seats; an earlier open-bottom coupon does not check that new surface. The repeatable first-module acceptance procedure follows step 6.

## 1. Identify the assembly and lay out the parts

![Figure 1. Lower assembly, viewed from above with the deck removed](figures/s1-01-overview.svg)

The two track modules sit beside the retained chassis. The motor, both sprockets and track face **away from the chassis**. The unused circular root of each module projects toward the **rear**. Four removable brackets join the modules to the existing chassis holes. There is no pitch motor in this build.

Both wheels connect to the same printed body: the **drive wheel through the XL430 horn/output and motor case**, and the **idler through its hub, two bearings and fixed M6 axle**. The printed body then bolts directly to the two chassis brackets. The drive end has no separate external bearing; its radial and sideways loads still need qualification. The two idler bearings do not relieve the motor of the drive wheel's own loads.

“Carrier” in a CAD filename is **P1, the revised arm/track-module body with its motor housing built in**. It is not a second housing to buy or print. Inboard means toward the chassis; outboard means away from it.

| Already printed | Disposition |
| --- | --- |
| Chassis, P5 | Retain; bracket feet use existing holes |
| Upper deck, P6 | Retain unchanged; four columns and the board adapters are installed in steps 7–9 |
| Tip hubs, P3 | Replace the hub without rear retaining-cap holes with revision R2; print P8 as well |
| 3 mm spacers, P4 | Retain plain `hub_spacer_p0` rings after the complete stack check; large four-hole pivot spacers are different parts |
| Four earlier arms | Superseded; S0 starts with one revised P1 fit article, then a second for S1 |
| Separate pitch-motor housings and pivot spacers | Set aside; not used by the fixed base |

P1 fits the 220 mm bed in the supplied orientation, including the 5 mm brim. The 328 mm vehicle width is assembled size. The [CAD workflow](../../cad/README.md) reproduces these S0 fit files; they are not evidence of a qualified payload rating.

### Parts used by these steps

Quantities are loose components unless the row explicitly says “set.” Use the [purchasing BOM](bom-v2.md) for exact supplier links, combined fastener quantities, package sizes and owned stock. The [parts register](../../cad/staged_base.json) also contains the later four-module counts.

| ID  | Part                                                                                             | One module | Two-module base |
| --- | ------------------------------------------------------------------------------------------------ | ---------: | --------------: |
| P1 | Track carrier — [track_carrier_s1.stl](../../cad/out/stl/track_carrier_s1.stl) | 1 | 2 |
| P2 | Fixed bracket — [fixed_bracket_s1.stl](../../cad/out/stl/fixed_bracket_s1.stl) | 2 | 4 |
| P3 | Tip hub — [tip_hub_p0.stl](../../cad/out/stl/tip_hub_p0.stl); revised 626/M6 hub with three rear cap pilots, 19.3 mm bore | 1 | 2 |
| P4 | Hub spacer — [hub_spacer_p0.stl](../../cad/out/stl/hub_spacer_p0.stl); plain Ø9.5 × Ø6.3 × 3 mm ring | 2 | 4 |
| P5 | Chassis — [chassis_p0.stl](../../cad/out/stl/chassis_p0.stl); 200 × 152 × 6 mm | — | 1 |
| P6 | Upper deck — [deck_p0.stl](../../cad/out/stl/deck_p0.stl); 164 × 120 × 4 mm, prepared in step 7 and fastened to the chassis in step 12 | — | 1 |
| P7 | Drive-lead restraint — [drive_lead_restraint_s1.stl](../../cad/out/stl/drive_lead_restraint_s1.stl) | 1 | 2 |
| P8 | Idler bearing cap — [idler_bearing_cap_s1.stl](../../cad/out/stl/idler_bearing_cap_s1.stl) | 1 | 2 |
| M1  | XL430-W250-T drive motor                                                                         |          1 |               2 |
| W1  | Bare TB3 sprocket, rubber tyre removed                                                           |          2 |               4 |
| T1  | ICT-01 link                                                                                      |         40 |              80 |
| B1  | 626 bearing, 6 × 19 × 6                                                                          |          2 |               4 |
| A1  | M6 × 50 partially threaded socket-head axle; nominal 26 mm plain shank, supplier tolerance in BOM                                   |          1 |               2 |
| H1  | Supplied M2.6 × 5 **tapping** case screw                                                         |          4 |               8 |
| H2  | M2 × 4 wheel screw                                                                               |          8 |              16 |
| H3  | M4 × 25 socket bolt + **two** Ø9 × Ø4.3 × 0.8 washers + M4 nyloc, 7 mm across flats, 5 mm high   |     4 sets |          8 sets |
| H4  | M3 × 20 socket bolt + **two** Ø7 × Ø3.2 × 0.5 washers + M3 nyloc, 5.5 mm across flats, 4 mm high |     8 sets |         16 sets |
| H5  | Ø12 × Ø6.4 × 1.6 washer + M6 nyloc, 10 mm across flats, 6 mm high                                |      1 set |          2 sets |
| H6  | M3 × 16 socket bolt + two Ø7 × Ø3.2 × 0.5 washers + M3 nyloc, 4 mm high                          |     2 sets |          4 sets |
| H7  | Nylon cable tie, 2.5 × 100 mm                                                                    |          1 |               2 |
| H8 | M2×0.4 × 6 mm Phillips countersunk screw, DIN 965, head Ø3.8 maximum, PH0; **6 mm includes head** | 3 | 6 |
| C1  | ROBOTIS X3P 180 mm JST–JST TTL lead, supplied with XL430; reuse owned stock                      |          1 |               2 |

H3 therefore means eight bolts, sixteen washers and eight nuts for the whole base. H4 means sixteen bolts, thirty-two washers and sixteen nuts. H5 means two washers and two nuts. H6 adds four bolts, eight washers and four nuts. Step 7 lists the additional deck/board hardware; the BOM combines shared sizes.

Washer dimensions are outside diameter × bore × thickness, in mm. These sizes and nut heights define the modeled stacks. Do not substitute larger washers without checking the joint: a Ø12 M4 washer at the lower bracket bolt intersects the bracket foot. The CAD uses nominal socket-head envelopes of Ø7 × 4 high for M4, Ø5.5 × 3 for M3, and Ø10 × 6 for A1; bolt lengths exclude the head. The [BOM's fit details](bom-v2.md#fit-details-that-affect-substitutions) cover the selected suppliers' larger head diameters and washer tolerances, checked separately against this geometry.

Have a 5 mm hex key for A1, 3 mm and 2.5 mm hex keys for the specified M4/M3 socket heads, matching nut tools, the correct crosspoint driver for H1/H2, calipers and a bearing seating tool that contacts the outer race. Keep the power sources disconnected throughout steps 2–6.

## 2. Install one motor and its lead

**Take:** P1 ×1, M1 ×1, C1 ×1, H1 ×4, W1 ×1 and H2 ×4. Leave the track off.

The [ROBOTIS XL-430 drawing dated 24 March 2018](https://www.besttechnology.co.jp/modules/knowledge/gate.php/new_XL430_dimension.pdf.pdf?_noumb=&openfile=new_XL430_dimension.pdf&refer=Dynamixel+XL430-W250&way=attach) specifies a 34 mm case, 2 mm horn projection and four M2 wheel holes on a Ø16 circle. With the case seated at module Z=10, the horn face and idler wheel face are both Z=46. The model includes the horn and central projection; no extra drive-wheel spacer is required.

![Figure 2. Motor orientation, lead direction and selected mounting holes](figures/s1-02-motor.svg)

![s1-02-cable-route](figures/s1-02-cable-route.svg)

1. With M1 still outside P1, seat C1 in one TTL socket. Dress its wires in the motor's molded side channel. Use the channel that will face **upward on the installed vehicle**. Keep the unused socket empty. Do not remove the motor's rear cover or route through its optional rear idler opening.
2. Place P1 with its pocket accessible, circular root to the left and idler end to the right. Seat the motor with the horn outboard and the **long connector end toward the idler**. Lay the wire bundle through the open side/plate cut as you lower the motor. The terminated connector stays in the motor; it is never pulled through a plate hole. Outside the case, dress the bundle to the R12 bend in Figure 2C, then inboard toward the chassis. The route allows a bundle up to Ø4.5 mm and leaves the root opening unused.
3. The housing has four counterbored holes on each side. Use **both holes in the row nearest the horn face on each side**, four H1 screws total, as filled in Figure 2B. Leave the row nearer the carrier plate empty. In module CAD coordinates the selected pairs are (X=50, Z=33) and (X=74, Z=33), on both side walls. This matches the retained R1 four-screw arrangement.
4. Start all four screws before seating the heads. Each passes through the counterbored wall into the motor's plastic mounting hole; add no washer. Use the supplied tapping screws, not similarly sized machine screws. The remaining printed wall is nominally 2 mm. A screw that bottoms before its head seats, or needs force to align, indicates a failed fit.
5. Remove the rubber tyre from W1. Place the sprocket against the motor horn and align its four mounting holes. Start four H2 screws, then seat them evenly without forcing the plastic threads. There is no hub, bearing or P4 spacer between the drive sprocket and horn.

**Check before continuing:** the case sits without being forced, all selected heads seat in their recesses, the connector can be removed, and neither the lead nor the housing touches the sprocket during hand rotation. The four-screw fixing remains subject to loaded qualification; no tightening torque is established.

The wheel's 2 mm mounting plate leaves approximately 2 mm engagement for each M2 × 4 screw, within the horn drawing's 3.5 mm maximum thread depth. Use the four tapped M2 positions; the four smaller alternate holes are not the wheel-screw positions. For H1, the 2 mm housing wall and 0.3 mm case clearance leave approximately 2.7 mm screw penetration. Seat the tapping screws by hand with a short driver; do not use a powered driver.

The [ROBOTIS XL430 manual](https://emanual.robotis.com/docs/en/dxl/x/xl430-w250/#connector-information) identifies the TTL connector and pin numbering. Do not infer pinout from this diagram's colours. Keep motor power disconnected when changing connections.

## 3. Assemble the idler hub and axle

**Take:** revised P3 ×1, P8 ×1, H8 ×3, B1 ×2, P4 ×2, A1 ×1, H5 ×1 set, W1 ×1 and H2 ×4. H8 is a **flat Phillips countersunk M2×6 DIN 965 screw**, measured including its head; H2 remains the **M2×4 pan-head wheel screw**.

**Retention correction:** the earlier hub could slide off the bearings even with the axle nut tight. The four front holes attach the wheel to the hub; they do not attach the hub to the axle. Revision **P0-S1-2026-11-02-R2** adds three rear pilot holes and the separate P8 cap. Reprint P3 and print P8; the carrier, axle, 626 bearings and plain P4 spacers remain the same. Confirm this revision in `cad/out/FIT_ARTICLES.json` before using a downloaded STL.

![Current idler parts and their exact filenames](figures/s1-00-idler-parts.svg)

Identify P3 by its **Ø30 front flange, Ø27 waist and Ø30 rear collar with three pilot holes**. It is 21.5 mm long. Its rear bearing cavity is Ø19.3 × 15 mm deep; its front centre opening is Ø11. P8 is the separate Ø30 × 2 mm ring with three countersinks and a shallow circular relief on the opposite face. P4 is the plain **Ø9.5 outside × Ø6.3 bore × 3 mm** ring. The large four-hole `pivot_spacer_p0.stl` is not used. The older straight-cylinder 608 hub and the uncapped stepped hub are superseded.

The owned bearings are **626: 6 mm bore × 19 mm outside × 6 mm wide**. The failed 18.9 mm bore was enlarged to 19.3 mm after the unlabelled F2 sample accepted the bearing in alternating holes. That result did not identify a precise calibrated allowance. Use the same material and slicer settings; remove burrs without enlarging the bore. Both bearings must seat fully without hammering, rocking or turning in the hub. The cap supplies axial retention; it does not cure radial looseness.

![Idler assembly, cap fastening and axial retention](figures/s1-03-idler.svg)

1. With P3 empty, check that the three H8 screws start straight in its **printed rear pilots** using a short PH0 driver. The pilots are Ø1.7 × 5 mm deep. Remove the screws and any plastic swarf before inserting bearings. Do not force a screw that will not start, use a powered driver or substitute a longer screw. No drilling is part of this revision.
2. Insert the first B1 through P3's large rear opening and seat it against the internal front shoulder, pressing on the **outer ring**. This shoulder is relieved around the seal and inner ring.
3. From the **wheel side**, insert A1 **threaded end first** through P3's Ø11 opening and the first bearing. Its head stops on the bearing's inner ring, recessed 0.5 mm behind the wheel mounting face. Hold the bolt while building the stack; the enlarged opening has no floor that traps its head.
4. From the rear, slide one P4 onto the axle against the first bearing's inner ring, then insert the second B1. It sits at the end of P3. The first P4 is now between the two bearing inner rings.
5. Slide P8 over the axle. Its **shallow Ø19.6 circular relief faces the bearing; its three countersinks face the carrier**. Align the three holes with P3's rear pilots. Start all three H8 screws, then seat them evenly by hand. Their heads must be flush or slightly recessed and the cap must sit flat on the hub's rear collar. About 4 mm of each screw engages the hub; no nuts or washers are added. Do this before fitting the hub to the carrier, which obstructs the cap driver approach.
6. Slide the **second P4** onto the axle, through P8's central opening, against the rear bearing's **inner ring**. It remains a separate 3 mm spacer; it is not replaced by the cap. Pass A1 through P1's idler slot. Seat the H5 washer in the shallow 0.6 mm recess on P1's inboard face and add the nyloc nut. Start with the axle centred in the 8 mm adjustment travel.
7. Hold A1 with a 5 mm hex key from the wheel side and seat the axle nut. Both bearings must run on its plain shank. The nut clamps **inner rings → both spacers → carrier**. P3 and P8 rotate together around that fixed stack. P8's lip catches only the rear bearing's **outer ring**; its 0.2 mm nominal relief avoids clamping the two outer rings together. Confirm the lip and front shoulder clear the actual bearing seals.
8. Place W1 against P3's front flange and fasten it with four H2 screws. The four wheel holes are separate from the three cap holes. The M6 head stays recessed behind the wheel; its hex key remains accessible through the wheel's centre bore.

**Check before continuing:** with the axle nut seated, turn the wheel by hand and gently pull it outward. It must turn freely and remain captured, with only slight end movement (nominally 0.2 mm), rather than sliding off the bearings. Check the cap and its screw heads clear the carrier throughout a full turn; the nominal face gap is **1 mm**. Confirm neither bearing runs on axle threads and no screw has stripped. If it binds, rocks, rubs, or pulls off, stop and resolve that result before duplicating the module. Loosening the axle nut is not the cure for a bound bearing stack.

The nominal inner stack is unchanged: **6 mm bearing / 3 mm spacer / 6 mm bearing / 3 mm spacer / carrier**. P8 occupies 2 mm of the existing external spacer's 3 mm gap, around the spacer rather than in its clamping path. Hand retention and free rotation are initial checks; screw pull-out, printed cap strength, bearing fit and loaded durability remain unqualified.

## 4. Attach the two fixed brackets

**Take:** P2 ×2 and H3 ×4 sets. Do this before closing the track to preserve access to the outboard nuts.

![s1-04-brackets](figures/s1-04-brackets.svg)

1. Hold each P2 upright against the **inboard** face of P1 at its dedicated mounting pad. The bracket foot points inboard, toward where the chassis will sit. Leave the four holes around the circular root unused.
2. Fit two H3 sets per bracket. From inboard to outboard the order is **M4 bolt head → washer → 6 mm bracket upright → 10 mm carrier plate → washer → nyloc nut**.
3. Start both bolts in each bracket before seating either nut. Keep the feet aligned rather than pulling a misaligned bracket straight with its bolts.
4. Check that the bracket feet and module sit without rocking and that all four nuts remain accessible. The loose module now has two feet ready to land on the chassis.

The four fixed-mount holes are separate from the future root interface. Removing the brackets later does not require cutting the carrier. Use the same bracket print on both vehicle sides; its geometry is symmetric about its lengthwise centre.

**Check before continuing:** four M4 sets are present, with eight washers total; the feet point toward the body; no screw, nut or tool traps the drive lead. Inspect fit and tool access on the real parts before making the second module.

## 5. Fit the track

**Take:** T1 ×40. Both sprockets are already installed and bare.

![s1-05-track](figures/s1-05-track.svg)

1. Join the ICT-01 links into one 40-link chain, keeping the tread faces outward and every joint oriented consistently. Use the [ROBOTIS link assembly illustration](https://robotis.us/products/tb3-caterpillar-ict-01-40ea) for the molded pin/socket connection. Do not force a joint in the opposite direction.
2. Loosen the idler clamp just enough to slide the axle. Move the idler toward the drive wheel, wrap the chain around both sprockets and close the final joint on an accessible straight run.
3. Move the idler outward to remove excess slack while keeping free articulation. Nominal axle centres are 144 mm; the slot provides ±4 mm from the centre. Do not change the link count or force closure to conceal a fit problem.
4. Hold A1 through the wheel bore and clamp H5 with the axle in the selected position. Hand-turn the whole loop through several revolutions. Check each link joint, tooth engagement and lead clearance.
5. Mark the accepted axle position on the carrier. Record the centre distance so the second module starts from a known setting.

**Check before continuing:** the loop closes within the slot travel, runs without binding or derailing by hand, and cannot reach the lead through its available slack. No numerical tension, loaded retention or service life is yet established. Tightening the axle nut clamps the chosen position; it does not set track tension.

At S0, continue with the first module's chassis attachment and restraint in step 6, then perform the first-module acceptance checks. A powered bench test needs the bench supply, a reachable output switch and the controller checks in [v2 commissioning](commissioning-v2.md). Do not duplicate a failed fit.

## 6. Attach the modules to the chassis

**Take:** two inspected modules, P5 ×1 and H4 ×16 sets. Leave the deck off and support the chassis so its underside remains accessible.

For the first S0 article, use one module and eight H4 sets on its side only. Fit its P7 restraint below and complete the acceptance checks before printing the second module. The following counts and drawing show the finished two-module base.

### Find the bracket holes on the printed plate

The coordinates in this guide are **millimetres, not hole numbers**. The origin is the centre of the 200 × 152 mm plate, at its centre hole. X increases toward the front, Y toward the robot's left and Z upward from the top surface. A bracket's centre position is halfway between its two mounting-hole rows; it is not a foot-screw location.

Orient the plate with its **200 mm length running front to back**. The end nearest the **two shorter strap slots running lengthwise** is the **rear**; put that end toward you and the opposite end away from you. The two longer strap slots near the middle run across the width. The drawing below includes those cutouts and the actual hole pattern so the printed plate can be matched to it.

Count rows **from the front along an outside column of holes**, starting with row 1 at the first hole, 4 mm from the front edge. Hole centres are 8 mm apart. On each side, use **columns 1 and 3 counted inward from that side's long edge**: their centres are 4 mm and 20 mm from the edge. Leave column 2 between them unused by the bracket screws.

| Bracket on either side | Hole rows counted from front | Hole-centre distances from front edge | Columns counted inward from nearest long side |
| --- | --- | --- | --- |
| Front bracket | **8 and 10** | **60 and 76 mm** | **1 and 3** — 4 and 20 mm from side edge |
| Rear bracket | **14 and 16** | **108 and 124 mm** | **1 and 3** — 4 and 20 mm from side edge |

Each bracket uses the four intersections of its two rows and two columns. Its holes form a **16 × 16 mm square**, with one unused grid position between adjacent screws. For example, the front-left bracket uses row 8/column 1, row 8/column 3, row 10/column 1 and row 10/column 3. Repeat from the right edge for the right-hand brackets.

The foot points inward onto the plate; the upright stands outside the long edge. The bracket's outer face is **12 mm beyond the plate edge**, so do not try to make the upright flush with that edge. Fit the screws loosely until both brackets on a module align.

![s1-06-chassis](figures/s1-06-chassis.svg)

1. Place both modules beside P5 with their drive sprockets outboard and their circular root extensions rearward. The drive wheel axes are behind the chassis centre; the idler axes are ahead of it. Identify left and right while looking forward along the robot.
2. Land the four bracket feet on the row/column positions above. A foot uses four holes. No drilling of the retained chassis is specified.
3. Insert each H4 set from above: **M3 head → washer → bracket foot → chassis → washer → nyloc nut below**. Start all sixteen sets loosely. Access the underside now; do not postpone fitting those nuts until the deck is on.
4. Align the modules and seat the fasteners progressively, avoiding crushed feet or a bowed chassis. The two brackets on each side must share the load without rocking.
5. Turn both tracks by hand again. Check the M4 nuts, M3 ends, lead and chassis edge for contact. Ensure removal of a drive lead will not require dismantling a track.

### Fit the drive-lead restraints

![s1-08-lead-restraint](figures/s1-08-lead-restraint.svg)

Use P7 ×2, H6 ×4 sets and H7 ×2 for the complete base. The same printed stand serves both sides, with its **open side facing forward and its solid upright toward the rear**.

Use **rows 19 and 20 counted from the front, in column 2 counted inward from the nearest long side**. The rear is the end nearest the two short, lengthwise strap slots. Count rows along the outside column, starting at the first hole 4 mm from the front edge, then move one column inward to the restraint holes.

| Restraint | Rows from front | Column counted inward | Hole-centre distances from edges |
| --- | --- | --- | --- |
| Left P7 | **19 and 20** | **2 from the left edge** | **148 and 156 mm behind the front; 12 mm from the left edge** |
| Right P7 | **19 and 20** | **2 from the right edge** | **148 and 156 mm behind the front; 12 mm from the right edge** |

Each stand uses **two adjacent holes, 8 mm apart fore/aft**, with no unused hole between them. These are behind the rear bracket's rows 14 and 16. Coordinate cross-check: row 19 is X=−48 and row 20 is X=−56; column 2 is Y=+64 on the left or Y=−64 on the right.

Insert H6 **from beneath the chassis**: head → washer → 6 mm chassis → 4 mm stand base → washer → nyloc. Start both nuts through the stand's open side before tightening. The CAD checks bolt insertion from below and side access to these nuts. Install these before the deck or payload obscures access.

Lay each lead across its stand at X=−51, Y=±64, Z=46.25. Pass one 2.5 mm tie down one top slot and up the other, closing it over the bundle without flattening the insulation. The modeled path from the motor side exit to the restraint is 43.85 mm, with R12 bend radius. Leave the rest of the factory 180 mm lead inboard for the OpenRB TTL connection after the cutoff check. Secure its free end temporarily above the chassis; no loose loop may hang beside or below the tread. Do not cut or extend the lead during this unpowered assembly.

To service a motor lead, disconnect power, unplug its body end, cut the restraint tie, and withdraw the motor plug through the open connector end. The track stays fitted. If a real connector cannot be reached that way, record the obstruction during the coupon/first-module check before duplication.

### Coordinate reference

These values describe the same placement in the robot coordinate frame; they are not hole indices. Origin: chassis top centre. X forward, Y left, Z up. Bracket centre X=+32 corresponds to the front bracket between rows 8 and 10; X=−16 is the rear bracket between rows 14 and 16.

| Attachment | Coordinates in mm |
| --- | --- |
| Left bracket foot holes | Every combination of X=−24, −8, +24, +40 with Y=+56, +72 |
| Right bracket foot holes | Same X values with Y=−56, −72 |
| Bracket centres | X=−16 and +32 on each side |
| Module-to-bracket screws | At each bracket centre, Z=11 and 29 |
| Module inboard faces | Y=+88 and −88 |
| Drive / idler axes | X=−72 / +72; Z=20 |

**Check before continuing:** all sixteen foot bolts have two washers and a nyloc nut; both tracks remain free after clamping; the structure does not rock or distort. The minimum nominal clearance to flat ground is only about 6.4 mm, so clearance must also be measured under the intended payload.

This completes the **proposed unpowered lower assembly**. After its fit checks pass, steps 7–9 describe the unpowered deck/board installation. Loaded strength and driving performance remain unqualified.

### First-module acceptance before duplication

1. With the track off, check that the motor seats and that the wheel face has no visible wobble during hand rotation. Check all four motor screw heads and all wheel screws for full seating without stripped threads.
2. Clamp the idler stack, mark the axle position and rotate the wheel. Gently pull it outward: P8 must keep the hub captured, with only slight end play. Confirm all three H8 heads are seated and the cap clears the carrier through a full turn. It must remain free-running with no hub-to-boss contact. Check that the bolt's plain shank supports both bearings.
3. Close the 40-link loop. Start with the axle at the slot centre; remove slack by sliding the idler, then clamp it. Hand-turn at least ten complete track circuits in each direction. Reject any repeating bind, link lift, derailment, or visible axle movement. Record the accepted axle centre distance; no numerical working tension is asserted from CAD alone.
4. Check the R12 lead bend, tie and free tail throughout that motion. Unplug and reconnect the motor lead once with the track fitted. Inspect insulation for pinching or scraping.
5. Attach the first module and its restraint to the retained chassis. Confirm the structure sits without rocking and that each specified nut can be reached. Mark the M4 joints and axle clamp with witness lines. Record unloaded ground clearance and any looseness.

Only after these checks pass, make the second P1 and its brackets/restraint. Loaded driving qualification remains a physical test after the actuator power switch is checked. Increase payload in measured increments, record chassis deflection, axle migration, motor temperature and lateral play, and inspect the witness marks after steering. There is no claimed payload rating or stair capability from the fit checks.


## 7. Prepare the upper deck

![Chassis and deck viewed from above, with the four matching column holes identified on each plate](figures/u1-01-deck-holes.svg)

Remove USB, compute and drive power. Stand the retained P6 deck on its four 60 mm M3 female–female columns. U3 is M3×8, U4 is M3×10 and U5 is a 7 mm OD, 0.5 mm thick washer.

1. Identify the front of P5 using step 6: the pair of short lengthwise strap slots is toward the rear. On P6, the large crosswise cable slot is toward the rear. Mark each front edge with removable tape.
2. Count **chassis rows 10 and 23 from the front**, using the uninterrupted outside column as the row reference. The support holes are **column 6 from each long side**. Their centres are 76 and 180 mm behind the front edge, 44 mm in from either side. These are separate from the track-bracket holes.
3. On the deck, use **rows 4 and 17 from its front**, **column 4 from each long side**. Centres are 30 and 134 mm behind the deck front, 28 mm in from either side. The chassis starts its grid 4 mm from the front; the deck starts 6 mm from the front. Do not transfer row numbers from one plate to the other.
4. With P6 off the robot, put one U3 screw through one U5 washer and down through each of those four deck holes. Thread a U1 column onto each screw from beneath P6. Seat each column end directly against the deck; hold its flats while tightening the screw gently. Add no washer between column and plastic. Four U3 and four U5 are used here.
5. Check the four column bodies are each 60 mm long and their lower ends lie in one plane. They will sit directly on the chassis. Set aside the four U4 screws and four U5 washers for final deck installation.

The top stack is screw head → 0.5 mm washer → 4 mm deck → column. M3×8 gives 3.5 mm nominal thread engagement. At the bottom, M3×10 passes through a 0.5 mm washer and 6 mm chassis, also giving 3.5 mm engagement. A screw that stops before clamping indicates a wrong length, blocked thread or incorrect column; do not compensate by piling on washers.

Before fitting the board adapters, mount the handed P11 bridge frame feet at X=+40/−32, Y=±56 mm, feet inward. Use four V1 M3×16 sets from below: washer, deck, foot, washer, nyloc. Keep the deck removable while fitting connectors and sensors.

![V2 top view showing the bridge holes on the upper deck, the camera holes on the chassis and the three board positions](figures/v2-mounting-plan.svg)

## 8. Fit the Pi 5 and rear boards

![Step 8 before fitting the bridge, showing the three v2 board mounts and their fastening stacks](figures/v2-deck-boards.svg)

Use the [Pi 5 centered R2 plate](../../cad/review/pi5-r2/pi5_adapter_centered_r2.stl). Print flat at 100%. The 64 × 128 × 3 mm plate has four 2.7 mm board holes and four 3.4 mm standoff holes. Face the USB sockets toward robot left. Place the four 12 mm M3 supports on the **24 × 96 mm** grid at X=−8/+16, Y=−48/+48 mm. Secure each support through the deck and plate with an M3×8 screw and washer at each end. Mount the Pi with four 6 mm insulating spacers and matched M2.5 through fasteners. Check driver access and insert the SD card before covering it. [Pi placement drawing](../../cad/review/pi5-r2/assembly-preview.png)

![Centered Pi 5 R2 plate in plan, with red deck-column holes and blue Pi screw holes](../../cad/review/pi5-r2/assembly-preview.png)

### Mount the OpenRB-150

The [OpenRB-150 plate](../../cad/review/openrb-bno085/openrb150_mount.stl) is the **90 × 30 mm plate** with four raised posts. The mount CAD specifies 2.4 mm bores in these posts. The finished diameter of the four PCB corner holes is still unknown.

| Joint | Hardware for one board | Where it goes |
| --- | --- | --- |
| OpenRB board to printed plate | **Fastener size pending the bare-board fit check.** | The design places four screw heads above the board and nuts beneath the plate. Check retention against the 2.4 mm printed bores before choosing hardware. |
| Printed plate to standoffs | **2 × M3×8 mm socket-head screws** and **2 × M3 flat washers** (7 mm outside diameter, 0.5 mm thick) | One screw and washer down through each end of the plate into a standoff. |
| Standoffs to deck | **2 × 12 mm M3 female–female standoffs**, **2 × M3×8 mm socket-head screws** and **2 of the same washers** | Reuse the two left P9 standoffs. Each has a screw and washer coming up from underneath the deck. Leave these in place if already secure. |

![OpenRB and BNO085 plates on the deck, with the robot front and board connectors marked](../../cad/review/openrb-bno085/placement.png)

1. Disconnect USB and both power supplies. Work with the deck on the bench. If the old P9 OpenCR plate is fitted, remove it. Looking forward along the robot, locate its two **left-hand standoffs**, 80 mm apart front to rear. Both stay in their original holes. If installing them on a bare deck, put a washer under each M3 screw head and fasten the standoff from below.
2. Check the **bare board** first. Use the four round mounting holes, one at each corner. Measure the screw across the outside of its threads with calipers. To gauge a hole, slide a known-size smooth pin or the blunt shank of a marked drill bit into it by hand. Stop at resistance. Keep the cutting end away from the PCB and leave the holes as manufactured. Record the board marking and the largest diameter that slips through all four holes.
3. Once a candidate screw slides freely through all four corners, check it against the plate off the deck. The stack includes the PCB, a 9 mm printed post, a 4 mm plate and a nut underneath. Check that the nut bears on the plate around its bore, the threads reach through the nut, and the screw head seats clear of nearby components. Leave the board unfastened if any of these checks fails.
4. After confirming a fastener, orient the plate posts up with the two larger end holes toward the robot’s left edge. Set the board components up, **USB-C toward the rear and the terminal block toward the front**. Verify its holes align with the posts and its underside pins clear the print. Fit all four board screws and nuts before lowering the plate onto the two left standoffs. Fasten the plate from above with the two M3×8 screws and washers, then check cable access with power disconnected.

### Mount the BNO085

Use the [Adafruit 4754 plate](../../cad/review/openrb-bno085/bno085_mount.stl) on the right side. Retain the rear-right standoff at (−104,−32) mm. Move the former front-right one five 8 mm holes rearward to (−64,−32). The pair is now 40 mm apart. Point the engraved triangle and the VIN/GND/3V/SCL/SDA/INT header edge forward. The QT sockets face left and right. Photograph these landmarks for the body-axis checks.

With the plate off the deck, insert four M2×12 screws (heads ≤4 mm diameter) through the PCB and its 5 mm printed posts. Fit four M2 plain nuts beneath the plate. Put a 7 mm OD × 0.5 mm washer under each M3×8 plate screw and fasten to the two standoffs. Each standoff also takes an M3×8 and washer from beneath the deck. Check solder-pin, connector and under-board clearance with power removed.

## 9. Fit camera, audio and LiDAR

![Exploded v2 LiDAR fixture from the rear, with scanner, four tall columns, bridge, two short columns, underslung carrier and deck](figures/v2-lidar-exploded.svg)

Fit the Pi 5 **22-pin-to-15-pin camera cable** to the selected CAM/DISP socket and Camera Module 3 with supplies disconnected. Follow connector contact markings at each end and close both latches squarely. Seat the WM8960 on the 40-pin header. Check its actual support height, underside component clearance, cooler clearance and microphone openings before tightening. Keep the Pi SD and cable latch accessible. The Pi 5 audit records the software and hardware still to test. [Pi 5 migration audit](pi5-migration-audit-2026-12-01.md)

Use the matched [forward20 bridge](../../cad/review/lidar-carrier-forward20/lidar_bridge_forward20.stl) and [forward20 interface carrier](../../cad/review/lidar-carrier-forward20/lidar_interface_carrier_forward20.stl). Place the scanner motor/connector to the rear. Use four 35 mm M3 columns for the A1, M3×10 with a washer from below the bridge and another from above each scanner foot. Confirm the actual foot holes and screw reach. Suspend the carrier at X=−24, Y=±24 mm on the two 15 mm M2.5 columns. Use the V5 hardware in the BOM. Confirm both connectors can be inserted and removed with a straight exit and a relaxed cable bend. A board-specific insulating cradle and strain relief are still needed for mobile use. A secured separate bench support suffices for stationary checks. [Bridge placement drawing](../../cad/review/lidar-carrier-forward20/preview.png)

Attach the bridge to the P11 top rails with four V1 M3×16 sets from above (washer, bridge, rail, washer, nyloc). Check scanner rotation, USB access, HAT clearance and cable removal with the actual equipment.

![Top views of the two forward20 prints, with the matching relocated suspension holes ringed in orange](../../cad/review/lidar-carrier-forward20/preview.png)

![Fastener order for the bridge feet, bridge top, scanner, audio HAT and interface carrier](figures/u2-03-sensor-stacks.svg)

The HAT stack in the drawing is conditional on the measured header gap. The two short carrier columns go in the orange-ringed holes on the forward20 prints.

## 10. Assemble the pan and tilt head

**The camera base and swivel join through the pan servo and its horn.** P13 is the fixed base on the chassis. P14 is the U-shaped rotating yoke (the swivel). The servo body is held in P13; the servo's supplied horn bolts beneath P14 and fits onto the servo's upward-facing splined shaft. There is no direct P13-to-P14 bolt. P16 belongs to the separate horizontal **tilt** pivot, not between the base and swivel.

![Rear-exit P13 base and tie saddle, top-loading P14 yoke and crossbar, P15 cradle and P16 tilt bush](figures/v2-camera-parts.svg)

**Take:** P13, the top-loading P14 and its crossbar, P15, the [4.5 mm pivot-sleeve fit candidate](../../cad/out/stl/camera_pivot_bush_4p5_trial.stl), two matched positional MG90S servos, their horns and supplied centre screws, four V1 M3×16 base sets and one M3×16 passive-pivot screw with the extra outside washers described below, all eight V3 M2×10 sets, four V4 camera fixing sets and one V8 cable tie. For the P14 crossbar also take two M2×10 screws, four 0.5 mm M2 washers and two plain M2 nuts. The original 4 mm P16 bound in an assembled print when its nyloc was tightened. V6 is a running sleeve to select only after the trial fit passes. These are allocations from the [sensor hardware BOM](bom-v2.md#sensor-mounting-hardware), not extra quantities.

**Match the bought interfaces:** nominal MG90S body 22.8 × 12.4 × 22.5, 32.5 mm flange span, 27.5 mm flange-hole pitch, 2.5 mm flange thickness and 5.5 mm shaft offset from the body centre. The [TowerPro listing](https://torqpro.com/product/mg90s/) does not fix every horn/flange offset. Each horn must fit the relieved centre and accept two M2 through-fixings at radius 6–9 mm; the candidate assumes a 2.5 mm horn plate. Confirm the supplied centre screw's thread and reach through the printed part. A matching spline alone does not establish a matching horn. Resolve a mismatch before assembly; the illustration's orange horn is schematic.

### 10.1 Fix the pan servo and base

Print one [rear-exit P13 STL](../../cad/out/stl/camera_pan_base_rear_exit_s1.stl) with the broad foot flat as exported. The [editable STEP](../../cad/out/step/camera_pan_base_rear_exit_s1.step) uses the same bed orientation. The revised pocket turns the pan servo 180° around its output shaft. The four chassis fixings, pan horn, yoke, crossbar, cradle and tilt bush can all be reused. The [placement drawing](figures/v2-lm2596-placement.svg) shows the raised tie saddle facing the drive battery.

1. With actuator power disconnected, remove the horn’s centre screw and lift the yoke and horn together if swapping an assembled head. Release the old tie, remove the pan servo and unbolt P13. Load the two M2 nuts from below into the new base’s hex pockets before bolting it down.
2. Hold the servo with its shaft up and toward the robot’s nose, lead end toward the battery. Lay the insulated lead into the open slot beside the rear flange seat, slide it to the center of the rear window and lower the servo. The plug stays outside the base. Check that both flanges sit flat. Fit the two V3 M2×10 screws and washers into the nuts and check that their tips clear the wire.
3. Attach P13 using four V1 M3×16 sets: **rows 1 and 3 from the chassis front, column 7 inward from each side**, X=+96/+80, Y=±24. Stack: **head → washer → base 4 → chassis 6 → washer → nyloc**. The base projects forward; the pan axis is X=108, **8 mm ahead of the chassis front**. Install the nuts before other front-bay equipment obstructs them.
4. Lay the wire straight back across the raised saddle. Thread the V8 tie sideways through the tunnel above the chassis and close it loosely over the jacket. Bring the mating three-pin servo harness up to the plug, leaving enough slack to unplug it by its housing. Seat the deck and check that neither it nor the battery strap touches the plug. Hand-sweep the head, then snug the tie without flattening the lead.

### 10.2 Join the swivel to the pan servo

The exploded view below shows the pan horn stack. The top-loading tilt wall and its two crossbar screws are shown in the following tilt step.

![Exploded rear-exit P13, pan servo, horn and yoke, with details of the open cable slot and raised rear tie saddle](figures/v2-camera-pan-assembly.svg)

1. **Bolt the horn to P14 while both are off the servo.** Put the horn against the **underside of P14's floor**, with its splined socket facing downward. Align its centre with P14's centre opening and two opposite horn holes with the floor's elongated slots. Use two V3 M2×10 bolts, inserted from inside the U-shaped yoke: **head → washer → P14 floor → horn → washer → M2 plain nut**. These two bolts attach the horn to the print; neither enters the servo shaft.
2. Lower the P14/horn subassembly onto the pan servo's spline. The horn, rather than a bolt between the prints, connects the rotating yoke to the servo. P14's floor sits above P13; it must not be clamped against the base.
3. With the yoke still empty, insert the servo's **supplied centre screw from above**, through P14's centre opening and horn, into the servo shaft. This is a third, separate fixing; it is not a V3 M2×10 bolt or the V1 M3 tilt-pivot bolt. Check engagement and retention on the actual servo without forcing the spline. Complete this joint before the cradle/camera obstructs screwdriver access.

The base and pan-servo body stay still; the horn and whole yoke turn together. Set the mechanical centre using a qualified servo procedure before powered use. The CAD's nominal pan −90..+90 range is not an established electrical limit.

### 10.3 Fit the tilt mechanism and camera

Use the [top-loading P14](../../cad/out/stl/camera_yoke_top_load_s1.stl) and [matching crossbar](../../cad/out/stl/camera_yoke_top_load_bar_s1.stl). Fit the side-exit tilt servo with the lead outside the wall.

![Crossbar fixing holes on the outside of P14](../../cad/out/svg/camera_yoke_top_load_fastening.svg)

![Exploded P15 above P14 with fastening diagrams for the driven horn, supplied servo centre screw and M3 passive pivot](figures/v2-tilt-cradle-connection.svg)

1. With power off and the cradle out, attach P14 to the pan horn following [the horn steps above](#102-join-the-swivel-to-the-pan-servo). Leave the crossbar off. The two lower outside hex pockets stop the servo-flange nuts turning, but **do not retain them** while the servo is lowered. Before fitting the servo, put an M2×10 screw through each empty flange hole from inside P14 and thread a 4 mm AF M2 nut onto it outside. Use the screws as handles to seat both nuts fully in their pockets; do not pull a tight nut in by force. Put a tiny spot of five-minute epoxy across one outside edge of each seated nut and the adjacent pocket wall, keeping the threaded holes and servo seat clean. Let it cure, then remove the two temporary screws. The epoxy only holds the nuts during assembly; the finished screws clamp the joint. Keep the top-loading channel clear.
2. Hold the MG90S above the open channel with its mounting tabs just inside the wall and the lead hanging outside. The shaft points toward the opposite upright. Sight across to its pivot hole to choose the correct orientation of the offset shaft. Lower the servo vertically between the posts. Both tabs should lie flat and their holes should line up with the lower pair of holes. Reuse the two M2×10 screws with a washer under each head, passing them through each tab and wall into the now-held nuts. If either tab sits proud or the lead is pinched, lift the servo out before tightening.
3. From outside, place the bar across the tops of the posts with the raised tongue in the gap. The two round holes are 4 mm below the post tops and 31 mm apart, centre to centre. From inside the U, pass an M2×10 screw and washer horizontally through each post and the bar, then fit a washer and plain nut outside. Snug both. Check that the lead clears the bar and screws.

4. Identify P15's driven ear by its **two elongated slots and small centre screw hole**. Both cradle ears have the same outside diameter; the other ear has only the plain Ø5.3 pivot hole. Attach the matched tilt horn to the driven ear's **outer face, towards the tilt servo**, using the remaining two V3 horn fixings with washers and plain nuts. The shaft relief faces the servo.
5. With the camera PCB still off, fit the cradle between the yoke arms, engage the tilt horn with its servo spline and install the supplied centre screw **from inside the cradle**. Preserve access to this screw until its thread/reach and retention are checked; do not force the cradle or yoke to overcome a horn mismatch. Align the plain-hole ear with the opposite yoke arm and fit the pivot described below.
6. For the passive pivot, insert the **M3×14** screw **from outside the yoke**, where its head and hex key have a clear approach. Read the stack towards the camera: **M3×14 head → Ø7 × Ø3.2 × 0.5 washer → yoke wall 4 → P16 bush 4 → Ø7 × Ø3.2 × 0.5 washer → M3 nyloc**. P16 passes through the cradle ear's Ø5.3 hole. The **3 mm ear surrounds the 4 mm bush**; it is not another layer squeezed between the bush and washer. Before tightening, check that the bush protrudes approximately **0.5 mm from each face** of the ear. The fixed wall and inner washer must clamp the bush, leaving the ear free to turn around it. An M3×12 is too short for this nominal 13 mm stack; its tip stops about 1 mm inside the nyloc. An unshimmed M3×16 tip intersects a camera support post. **If only M3×16 is available**, put **three additional Ø7 × Ø3.2 × 0.5 mm washers under the outside screw head**, for four washers outside and one inside. This adds 1.5 mm to the outer stack, clears the tip in the CAD and leaves nominally 1.5 mm of thread past the nut. Keep all extra washers outside the yoke; adding them inside would squeeze the moving ear. Check the actual fit and nylon-ring engagement before use.
7. The camera support posts block a straight socket approach to the **inner nut**. With the camera PCB still off, bring a slim 5.5 mm open-end spanner in from the cradle's open front to hold the nyloc, and turn the screw head from outside the yoke. Check the actual spanner, printed posts, screw-tip clearance and full nylon-ring engagement. Do not force a tool between the posts. Tighten onto the stationary bush, then check that the carrier swings freely over its intended range with the tilt horn disengaged. **If loosening the nut frees the carrier, the clamped assembly has failed its fit check**, even if the bush sticks out past the ear before tightening. Do not leave the nyloc loose or add washers between the ear and yoke as a remedy. Remove the pivot and inspect the sleeve and washer faces. The [4.5 mm trial sleeve](../../cad/out/stl/camera_pivot_bush_4p5_trial.stl) ([editable STEP](../../cad/out/step/camera_pivot_bush_4p5_trial.step)) gives 1.5 mm total nominal axial clearance around the 3 mm ear, instead of P16's 1.0 mm; the ear can slide along that space. Print it flat, replace P16, and test the bare carrier with no camera or tilt servo connected. With this longer sleeve, use the available **M3×16 plus two additional 0.5 mm washers under the outside head** (three outside total, one inside). The nominal stack leaves 1.5 mm of screw beyond the nyloc; CAD checks the shaft, inner washer and nut clear the carrier over the stated sweep. Confirm the tightened stack leaves axial play at the ear, the carrier swings freely, and the nyloc's nylon ring is engaged. This is a fit candidate, not a physically qualified repair. Complete the horn and pivot checks before adding the PCB. A running sleeve must have the same **measured** fit and resist clamp deformation.

![Closeups of P15's driven horn with the servo pulled away, and the assembled passive bush and pivot in P14](figures/v2-tilt-cradle-assembly.svg)

8. Attach Camera Module 3 Standard to P15's **four integral 8 mm posts**, lens forward and CSI connector downward. Use four V4 M2×16 screws from the camera side, Ø4.5 × Ø2.2 × 0.5 nylon washers against the PCB, and matching washers/M2 nuts behind the cradle. Nominal thread projection is about 1.3 mm using the drawing's 1.12 mm board allowance. Check that the tilt centre-screw head clears the PCB. Open the CSI latch and fit the ribbon while connector access is clear; do not place the PCB directly against the rear plate.

The candidate tilt axis is Z=72. CAD checks cover nominal tilt −45..+30, but horn fit, electrical limits and the real ribbon sweep still require qualification. Check the head leads below before powered motion.

### Route the head leads

**Pan (W14):** follow the rear window and saddle in step 10.1. The pan-servo body stays fixed to P13, so its wire can stay with the chassis. **Tilt (W15):** its servo rides on P14. Leave enough slack where its lead crosses from the turning yoke to the chassis for the full intended pan sweep. Allow the camera ribbon to move through both pan and tilt, and route it separately from the servo leads. The servo supply and ground connections are shown in [step 11.1](#111-install-the-lm2596-buck-converter).
Check the loose ribbon and tilt lead over the actual usable travel with the mechanism unpowered. Set electrical endpoints short of binding during commissioning.

## 11. Install and inspect the power hardware

### 11.1 Install the LM2596 buck converter

Use **one of the owned LM2596 modules for both pan and tilt**. Set it up on the bench while the deck is off. Leave the battery, both servo plugs and the OpenRB disconnected.

![Orange LM2596 on the chassis between the battery and rear-exit P13, with a seated-deck side view and the short pan lead passing over its saddle](figures/v2-lm2596-placement.svg)

**What it sits on.** Print one [LM2596 trial plate](../../cad/out/stl/lm2596_mount_43x21_trial.stl) and two [4 mm insulating spacers](../../cad/out/stl/lm2596_mount_spacer_4mm.stl). The board rests on the plate's four raised pads, leaving space for underside solder joints; the two spacers lift the plate off the lower chassis so the board nuts cannot bear on it. The [exploded mounting view](figures/v2-lm2596-mount.svg) shows the stack. Both parts print flat as exported without supports; their [editable STEP files](../../cad/out/step/lm2596_mount_43x21_trial.step) and `cad/lm2596_chassis_mount.py` are the source for this trial.

This mount follows a publicly documented [43 × 21 mm board outline](https://make.epfl.ch/storage/media/1205/Module_LM2596.pdf#page=3) and a [two-hole layout about 6 mm from the board ends](https://surplustronics.co.nz/products/6943-dc-dc-adjustable-step-down-module-lm2596). It uses slots near both long edges because boards sold as LM2596 differ. **Compare the actual board to the plate before mounting**: its holes must land fully over two opposite pad slots (or all four if provided), with all components and terminals clear. Do not force a mismatched board, drill its PCB, or treat the printed pattern as a verified match to the owned module.

With the nose pointing away from you, put the plate directly behind P13 and ahead of the drive battery, centered at X=+48, Y=0 mm with its long side left to right. It uses two existing lower-chassis holes at X=+48, Y=±32 mm, clear of the board-fixing pads. For a bench test, support the loose module on a stable nonconductive surface with its underside clear of metal. Check the installed trial mount and leads against the battery strap, deck edge and returning pan wire before wiring.

![LM2596 wiring, with switched and fused actuator power at the input and both servo plugs on the 5 V output](figures/v2-servo-power.svg)

1. Read the four terminal labels on the module. With a current-limited bench supply switched off, wire its positive to **IN+** and negative to **IN−**. Put a multimeter in DC volts across **OUT+** and **OUT−**, red probe on OUT+. Apply 11.1 V to the input and adjust the trim screw until the meter reads **+5.0 V**. If the module has fixed output, verify that reading before using it. Turn the supply off and complete the [isolated load test](commissioning-v2.md#g2--verify-regulator-and-independent-cutoff) before attaching a servo.
2. With power removed, first bolt the matching board to the loose plate through two diagonal pad slots using M2×12 screws, nylon washers against the PCB and plain M2 nuts under the plate; use all four holes if the board has a matching four-hole pattern. Fit the two printed spacers under the plate's chassis holes and attach it using two M3×20 screws, four Ø7 × Ø3.2 × 0.5 washers and two M3 nylocs: head → washer → plate → spacer → 6 mm chassis → washer → nut. Hold the deck in place and sweep the head by hand. Check clearance under solder joints and around the regulator, plus access to the trimmer and terminals. Secure cable jackets to the stationary chassis. Complete these fit checks on the actual board before powering it on the robot.
3. Wire the installed harness against the table. Identify the pinout on each servo plug before inserting contacts.

| LM2596 terminal | Connection on the robot |
| --- | --- |
| **IN+** | Switched actuator positive through the head-branch fuse FH |
| **IN−** | Actuator supply negative |
| **OUT+** | Split to the +5 V pins of the pan and tilt plugs |
| **OUT−** | Split to both servo ground pins and provide the common signal reference to OpenRB GND |

| Camera servo | Supply pin | Return pin | Signal pin and cable route |
| --- | --- | --- | --- |
| **Pan, W14** in fixed P13 | E06 OUT+ → verified red pin | E06 OUT− → verified brown pin | Verified orange pin → proposed OpenRB **D5**. The lead exits P13's rear saddle and stays with the chassis. |
| **Tilt, W15** on rotating P14 | E06 OUT+ → verified red pin | E06 OUT− → verified brown pin | Verified orange pin → proposed OpenRB **D6**. Leave a free loop between the turning yoke and fixed chassis; keep it clear of the CSI ribbon and pivot. |

These colors describe the candidate MG90S; confirm the actual servo leads and plug orientation before making either three-pin harness. Join E06 OUT− to **OpenRB GND** for the signal reference. Keep E06 OUT+ separate from the Pi, the OpenRB 5 V pin and all DYNAMIXEL sockets; never put +5 V on D5 or D6. With **both servos unplugged**, check continuity from each connector to its intended terminal and check for shorts between supply, return and signal. Power the regulator and measure +5.0 V with correct polarity at **each plug** relative to its own return; check that switching off actuator power removes it while OpenRB remains on USB. Then switch power off before connecting a servo. Follow the [one-at-a-time and combined head tests](commissioning-v2.md#g3--identify-and-move-one-actuator-at-a-time) before full travel.

### 11.2 Connect actuator power

For bench work, use the current-limited supply's reachable output switch. The original ROBOTIS battery died; the replacement candidate is a 3S pack with an XT60 main connector. For battery operation, use a correctly polarized matching XT60 pigtail, then run battery positive through a main fuse near the pack and a reachable, maintained DC on/off switch. Split its output into the fused OpenRB Terminal VIN drive feed and the fused LM2596 IN+ feed. Connect the battery negative return to OpenRB GND and LM2596 IN−. Use the pack's main XT60 plug, not its balance connector. Check actual connector polarity before mating the harness and set the OpenRB jumper for Terminal VIN. **Do not connect the full pack to the XL430 drive branch yet:** the 3S pack reaches 12.6 V fully charged, above the XL430's stated 12.0 V maximum; select and qualify drive-side voltage conditioning first. Size the switch, fuses and wire for the actual pack voltage and combined DC load, including startup. The Pi keeps its own supply so recordings can continue with the tracks and head switched off. [Power diagram](hardware-v2.md#power-and-signal-connections)

## 12. Close the deck and commission

Route the two XL430 leads inboard to the OpenRB, separate them from the camera ribbon and check all plugs can be released with the deck seated. Leave slack for service. Hand-sweep the head, turn the tracks and check wires against the shell. Once all underside work is accessible and secure, seat the four deck columns on the chassis. Fit four U4 M3×10 screws with washers from the chassis underside into the columns.

Proceed through [v2 commissioning G0–G6](commissioning-v2.md). Finish a run by commanding zero motion and switching off actuator power before stopping recorders and shutting down the Pi.
