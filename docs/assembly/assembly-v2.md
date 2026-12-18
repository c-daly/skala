# Skala assembly v2

Updated 2026-12-14. Build this revision with the Pi 5, OpenRB-150, separate Adafruit BNO085 and a Pi-controlled camera servo board. Jump to [build the battery bay](#61-build-the-battery-bay), [connect the servo controller](#111-connect-the-camera-servo-controller) or [connect drive power](#112-connect-drive-power). Use the [v2 parts list](bom-v2.md) to sort hardware.

![Lengthwise battery fit trial, rear access and retained P6 deck](figures/lengthwise-batteries.png)

The [lengthwise fit trial](lengthwise-batteries.md) keeps the existing chassis and upper deck. Both batteries come out to the rear in CAD. Check the printed fit and the actual connectors before relying on that clearance. The pan lead exits the rear of P13 and must reach the servo controller on an insulated, retained mount. Leave the deck removable until step 12.

**Tracks already fitted?** Check the installed fasteners and retention in steps 2–6. Leave sound track modules in place and start at [step 6.1](#61-build-the-battery-bay) with P6 off. [Print the four-page battery bay guide](Skala-Battery-Bay-20261214.pdf) for the bench. If the pan lead projects from the nose, swap the fixed P13 base using [step 10.1](#101-fix-the-pan-servo-and-base). The OpenRB board fastener and battery fit still need physical checks.

## 0. Print the small fit article first

Use these current S0 files, already oriented on the print bed. Do not use the older arm STLs in `cad/out`.

Use `uv run cad/build.py` for the track fit articles. Match P3 to its retained STEP and the P8 cap to the three rear pilot holes. Get the [battery prints separately](lengthwise-batteries.md#print-set). The active upper parts have their own downloads in steps 7–10.

| File | Bed footprint and height | Print order |
| --- | --- | --- |
| F1 Motor fit coupon — [motor_fit_coupon_s1.stl](../../cad/out/stl/motor_fit_coupon_s1.stl) | 70 × 55.3 × 43 mm | One first; includes the actual motor pocket, selected screw holes and widened lead exits |
| F2 Bearing fit coupon — [bearing_fit_coupon_s1.stl](../../cad/out/stl/bearing_fit_coupon_s1.stl) | 125 × 33.5 × 6 mm | Retain the existing sample; no repeat sample print is required for the 19.3 mm hub trial |
| P1 Track carrier — [track_carrier_s1.stl](../../cad/out/stl/track_carrier_s1.stl) | 183.35 × 183.35 × 43 mm | One after F1 passes; already turned 45°. Resolve the separate hub fit before duplicating modules |
| P2 Fixed bracket — [fixed_bracket_s1.stl](../../cad/out/stl/fixed_bracket_s1.stl) | 38 × 36 × 32 mm | Two for the first module; supplied lying on its broad side |
| P3 Tip hub — [tip_hub_p0.stl](../../cad/out/stl/tip_hub_p0.stl) | Ø30 × 21.5 mm | Revised hub with three rear pilot holes; wheel flange down, open bearing cavity up |
| P8 Idler bearing cap — [idler_bearing_cap_s1.stl](../../cad/out/stl/idler_bearing_cap_s1.stl) | Ø30 × 2 mm | One per revised hub; supplied countersinks down, shallow bearing relief up; no supports; check complete stack before duplication |

For a 0.4 mm nozzle, use PLA/PLA+, 0.20 mm layers, six walls, six top/bottom layers and 40% gyroid infill. Start at 215°C nozzle / 60°C bed, 45 mm/s outer walls, 60 mm/s inner walls and 25 mm/s first layer; use the filament maker's temperature range if 215°C falls outside it. Open the enclosure door and use the PLA cooling profile. Add a 5 mm brim. Enable removable build-plate supports beneath the motor coupon/carrier's side-window roofs; P2, P3 and P8 need no supports in the supplied orientations. Do not rotate these files onto a different face.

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
| Upper deck, P6 | Retain unchanged. Two side frames replace the four 60 mm columns. Prepare P6 in step 7 and fasten it in step 12. |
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
| H8 | M2×0.4 × 6 mm Phillips countersunk screw, DIN 965, head Ø3.8 maximum, PH0; **6 mm includes head** | 3 | 6 |
| C1  | ROBOTIS X3P 180 mm JST–JST TTL lead, supplied with XL430; reuse owned stock                      |          1 |               2 |

H3 therefore means eight bolts, sixteen washers and eight nuts for the whole base. H4 means sixteen bolts, thirty-two washers and sixteen nuts. H5 means two washers and two nuts. Set aside the [battery and frame hardware](bom-v2.md#battery-bay-and-deck-fasteners) separately for steps 6.1 and 12.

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

At S0, continue with the first module's chassis attachment in step 6, then perform the first-module acceptance checks. A powered bench test needs the bench supply, a reachable output switch and the controller checks in [v2 commissioning](commissioning-v2.md). Do not duplicate a failed fit.

## 6. Attach the modules to the chassis

**Take:** two inspected modules, P5 ×1 and H4 ×16 sets. Leave the deck off and support the chassis so its underside remains accessible.

For the first S0 article, use one module and eight H4 sets on its side only. Complete the acceptance checks before printing the second module. The following counts and drawing show the finished two-module base.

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

### Route the drive leads

The P7 wire restraint posts are **not installed**: the motor leads do not reach the proposed posts while leaving enough length for the controller connection. Do not fit P7 or its dedicated hardware for the current assembly. Check lead reach again with the lower sled fitted.

Keep each factory lead away from the track and sharp edges, with its plug reachable for service. The new printed deck supports may carry open cable guides, but place those guides against the **actual installed lead reach**, allow a relaxed bend and leave enough slack for plugging into the OpenRB. The support and cable route are not yet dimensioned or physically qualified. Do not run mobile drive tests with loose leads.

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

This completes the track installation. Once both modules pass the checks below, continue with the [battery bay](#61-build-the-battery-bay) before fitting the upper deck.

### First-module acceptance before duplication

1. With the track off, check that the motor seats and that the wheel face has no visible wobble during hand rotation. Check all four motor screw heads and all wheel screws for full seating without stripped threads.
2. Clamp the idler stack, mark the axle position and rotate the wheel. Gently pull it outward: P8 must keep the hub captured, with only slight end play. Confirm all three H8 heads are seated and the cap clears the carrier through a full turn. It must remain free-running with no hub-to-boss contact. Check that the bolt's plain shank supports both bearings.
3. Close the 40-link loop. Start with the axle at the slot centre; remove slack by sliding the idler, then clamp it. Hand-turn at least ten complete track circuits in each direction. Reject any repeating bind, link lift, derailment, or visible axle movement. Record the accepted axle centre distance; no numerical working tension is asserted from CAD alone.
4. Check the R12 lead bend, tie and free tail throughout that motion. Unplug and reconnect the motor lead once with the track fitted. Inspect insulation for pinching or scraping.
5. Attach the first module to the retained chassis. Confirm the structure sits without rocking and that each specified nut can be reached. Mark the M4 joints and axle clamp with witness lines. Record unloaded ground clearance and any looseness.

Only after these checks pass, make the second P1 and its brackets. Loaded driving qualification remains a physical test after the actuator power switch is checked. Increase payload in measured increments, record chassis deflection, axle migration, motor temperature and lateral play, and inspect the witness marks after steering. There is no claimed payload rating or stair capability from the fit checks.


## 6.1 Build the battery bay

**Use nine metal M3×16 flat-head countersunk machine screws to bolt the TalentCell sled to P5.** Two removable straps hold the battery on the padded sled. No screw goes into either battery.

Disconnect USB and both supplies. Remove both packs, support P6 as you lift it off and set aside the four old 60 mm columns and their screws. Keep the 12 mm board standoffs. Support P5 with room to reach underneath. This is an unpowered fit trial. Try empty parts and dummy packs first.

### Lay out the parts

| Where | Printed parts | Metal screws | Flat washers | M3 nylocs |
| --- | --- | --- | ---: | ---: |
| P5 floor | 1 [TalentCell sled](../../cad/review/lengthwise-batteries/stl/talentcell_sled.stl) | 9 × M3×16 **90° countersunk**, down | 9 | 9 |
| Above the sled | 1 [drive tray](../../cad/review/lengthwise-batteries/stl/drive_tray.stl) and 4 [40 mm posts](../../cad/review/lengthwise-batteries/stl/tray_post_40mm.stl) | 4 × M3×55 socket cap, **up** | 8 | 4 |
| Frame feet on P5 | 1 [left frame](../../cad/review/lengthwise-batteries/stl/deck_frame_left.stl) and 1 [right frame](../../cad/review/lengthwise-batteries/stl/deck_frame_right.stl) | 8 × M3×16 **socket cap**, down | 16 | 8 |
| P6 to frame tops, step 12 | Retained P6 | 10 × M3×20 socket cap, down | 20 | 10 |

For the [removable canopy](canopy-fit.md), use its `beam_left` and `beam_right` **in place of** the two plain frames. Fit the inserts off the robot. Both builds use the same sled, tray, four posts and through bolts. Omit the older three rails, crosswise tray and 36 mm spacers.

For the 31 M3×0.5 screws, [A2 stainless](bom-v2.md#battery-bay-and-deck-fasteners) is recommended. Set out 53 flat washers (Ø7 × Ø3.2 × 0.5 mm) and 31 metal locknuts with nylon inserts (5.5 mm across flats, 4 mm high). Take four removable straps, 10 mm wide and up to 1.5 mm thick, plus two 1 mm non-slip, non-abrasive pads. Have a straightedge, a 2 mm hex key for the listed flat heads, a 2.5 mm hex key for the socket caps and a slim 5.5 mm spanner ready.

**Find the holes.** As in step 6, count rows from the camera end along an outside line of P5 holes. Count columns inward from **each** long side. Column 10 is the single centre line. Keep counting across cutouts. Test one 40 mm post at row 9, column 4 on each side, flats parallel to the plate edges. The front posts and frame feet have only 0.5 mm nominal clearance to the track brackets. Stop if a post or washer cannot sit flat.

![Top view of the P5 holes and strap returns, with a section through one countersunk sled screw](figures/v2-battery-sled.svg)

### Bolt down the empty sled

1. Lay the sled flat on P5, countersinks up, continuous end wall toward the camera and two low stops at the rear. Centre it between the tracks. The sled projects **46 mm** past the rear edge of P5.
2. Line up **three holes per row**. On row **12** use column **7** from each side and the centre. On rows **21 and 24** use column **6** from each side and the centre. All nine must line up without drilling.
3. Start all nine screws from the battery side. Each goes **flat head in the recess → 4 mm sled → 6 mm P5 → one washer → nyloc underneath**. The 16 mm includes the head. Use a 90° head no wider than 6.4 mm. No washer under the head. Keep the eight raised socket heads of the same length for the frame feet.
4. Snug evenly by hand. Check that the threads pass through each nylon ring and the print stays flat. Sweep a straightedge across all nine heads. **If it catches, leave the battery out.** Check the head profile, burrs and seating. Never pull a high head into the print by force or hide it under padding.
5. Thread the forward strap down through one sled slot and the large P5 window beneath it. Run it **under P5**, then up through the opposite window and slot. The rear strap returns **under the exposed sled only**. Leave the ends accessible. Lay the 1 mm pad over all nine heads, clear of the slots.

### Add the tray and side frames

![Tray posts, frame feet and deck screws with the washer and nut positions for all three joints](figures/v2-battery-supports.svg)

1. If using the [PCA9685 trial plate](pca9685-mount-trial.md), check it now on its two 4 mm spacers at P5 row 7, column 6 from each side. Check the actual terminals, plugs and pan lead beneath the tray. Its hardware is separate.
2. Thread a strap through each opposing pair of tray slots, with the returns under the tray. Face the split end rearward. At P5 rows **9 and 21**, column **4** on each side, run each long screw **up from below** through **washer → P5 → 40 mm post → 3 mm tray ear → washer → nyloc above**. The four posts stand directly on P5 outside the sled. Check the tips clear the pack and leads.
3. Put the round tie hole at the rear of each frame, wide beam ledge inward and two top recesses outboard. A straight drop catches the front tray ear. Start just outboard of the ear, slide the feet inward above the bracket screw heads, then lower them onto P5. Keep the straps and motor leads free.
4. Use rows **6, 8, 23 and 24**, column **4** on each side. Install eight **M3×16 socket heads → washer → 4 mm foot → P5 → washer → nyloc below**. Use the short end of the hex key under the beam. Check the feet seat without bowing, the posts stand square and both tracks still turn freely by hand.
5. Trial-fit the **TalentCell below, USB-C end rearward** and the **3S pack above, main and balance leads rearward**. Put the second pad under the 3S pack. Close two straps per pack without squeezing either case. Check the rear strap against the [side button and display](https://m.media-amazon.com/images/I/61YEVwnRWiL._AC_SL1500_.jpg). Its centre is about 24 mm from the USB-C end in CAD. Keep ports and leads free, with no buckle or thick overlap between layers. Neither case should touch metal or rock. Remove the packs again before working with tools.

## 7. Prepare the upper deck

Dry-fit the [P6 deck](../../cad/out/stl/deck_p0.stl) on the two battery bay beams, **cable slot rearward**. Its underside should sit **75 mm above P5**. The four 40 mm posts support only the drive tray. Find the ten deck screws on **P6 rows 4, 6, 9, 13 and 16**, column **3** from each side. These two lines of holes are **80 mm apart**. Count from P6's own front edge. Keep the Pi and IMU plates and the LiDAR top plate removable until [final assembly](#12-close-the-deck-and-commission).

![P6 frame screws, bridge feet and camera base mounting holes](figures/v2-mounting-plan.svg)

### Fit the P11 LiDAR feet to P6

**The uprights stand outside the deck.** The pair spans 136 mm across the outside faces. P6 is 120 mm wide. Each upright overhangs by 8 mm, and each tab reaches **10 mm onto P6**. Only the tabs sit on the deck.

![Rear view of the bridge, enlarged section through the left foot and P6, and screw positions](figures/v2-bridge-feet.svg)

1. Lift P6 off the beams. Leave the electronics and [P12 top plate](../../cad/review/lidar-carrier-forward20/lidar_bridge_forward20.stl) off. Stand [P11L](../../cad/out/stl/lidar_side_frame_s1_L.stl) and [P11R](../../cad/out/stl/lidar_side_frame_s1_R.stl) on opposite sides. Face the two tabs on each frame **inward and down**, with the **longer 32 mm tab toward the camera** and the short 16 mm tab toward the cable slot.
2. On each long edge of P6, use the **outermost column, rows 2 and 11**. The centres are 4 mm in from the edge and 14 and 86 mm back from the front. Test one frame at a time. Both holes should line up **72 mm apart** along the deck. With both frames in place, the holes are **112 mm apart** across it. The narrower top rails have holes **56 mm apart along** each rail and **128 mm apart across** the pair.
3. Start all four **V1 M3×16 socket screws from below** through a Ø7 washer, 4 mm P6 and 6 mm foot. Fit another washer and an M3 nyloc on top. Hold the nut from the inside and turn the screw from below. Each lower washer has only **0.5 mm** to the edge. Check that it bears on the deck all the way round. With the canopy, its short arms will obstruct the hex key below the rear feet.
4. Rest P12 on the top rails, two narrow ribbon slots toward the camera. Check that all four top screws slide through by hand. Snug the feet evenly with the frames upright. Lift P12 off for board access. Leave P11 attached to P6. When lowering P6 onto the beams, check that the rear screw heads clear any canopy arms.

If the holes miss, [compare the parts with the full-size fit sheet](Skala-P6-Bridge-Fit.pdf). Print at 100% and check the scale bar. Check the two different frames, tab direction and deck width before tightening. Stop if alignment requires bending a frame or drilling P6.

## 8. Fit the Pi 5 and rear boards

![Step 8 with the P11 frames hidden to show the three v2 board mounts and their fastening stacks](figures/v2-deck-boards.svg)

Use the [Pi 5 centered R2 plate](../../cad/review/pi5-r2/pi5_adapter_centered_r2.stl). Print flat at 100%. The 64 × 128 × 3 mm plate has four 2.7 mm board holes and four 3.4 mm standoff holes. Face the USB sockets toward robot left. Place the four 12 mm M3 supports on the **24 × 96 mm** grid at X=−8/+16, Y=−48/+48 mm. Secure each support through the deck and plate with an M3×8 screw and washer at each end. Mount the Pi with four 6 mm insulating spacers and matched M2.5 through fasteners. Check driver access and insert the SD card before covering it. [Pi placement drawing](../../cad/review/pi5-r2/assembly-preview.png)

**Slide the R2 plate in from the side.** The tabs span 128 mm and catch on the P11 top rails if lowered straight down. Try the bare plate first with P12 and the rear adapters off. Centre the 64 mm edge between the two uprights on one side. Slide the plate across just above the standoffs, move it **8 mm toward the camera** and lower it onto the four supports. Check actual board, cooler and lead clearance separately.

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

Attach P12 to the [P11 top rails](#fit-the-p11-lidar-feet-to-p6) with four V1 M3×16 sets from above (washer, bridge, rail, washer, nyloc). With the **optional canopy**, use [two ultra-low-head screws](bom-v2.md#sensor-mounting-hardware) for the **rear pair on top of P12**. The roof overlaps ordinary socket heads there by 1.5 mm. The front pair and all four P6 foot screws keep the ordinary socket heads. Leave the covers off until the bridge is tight. Check scanner rotation, USB access, HAT clearance and cable removal with the actual equipment.

![Top views of the two forward20 prints, with the matching relocated suspension holes ringed in orange](../../cad/review/lidar-carrier-forward20/preview.png)

![Fastener order for the bridge feet, bridge top, scanner, audio HAT and interface carrier](figures/u2-03-sensor-stacks.svg)

Use the drawing for the fastening order. The filenames in its footer refer to the older bridge and carrier. Use the matched forward20 prints above, with the two short carrier columns in the orange-ringed holes. The HAT stack depends on the measured header gap.

## 10. Assemble the pan and tilt head

P13 bolts to the chassis and holds the pan servo. P14 is the rotating base. Its floor has a pocket for the pan horn. The separate P15 cradle has a second pocket for the tilt horn. Both pockets use the **straight 31.5 mm two-arm horn**, pictured on the right in the [MG90S dimension drawing](https://m.media-amazon.com/images/I/71He0vjWsdL._SL1500_.jpg). Each supplied centre screw holds its horn directly on the servo spline.

Use the [one-piece P14 rotating base](../../cad/out/stl/P14-pan-yoke-integral-horn-seat.stl), [one-piece P15 cradle](../../cad/out/stl/P15-cradle-integral-horn-seat.stl), existing [P14 tilt-servo retainer](../../cad/out/stl/camera_yoke_retainer_s1.stl) and freely running [4.5 mm pivot sleeve](../../cad/out/stl/camera_pivot_bush_4p5_trial.stl). Print replacement parts at 100% in their supplied orientations. For two existing positional MG90S servos, allocate six V3 M2×10 screws and plain nuts, eight 0.5 mm washers, four V4 camera fixings, four V1 base fixings and the existing M3 passive-pivot stack. See the [sensor hardware BOM](bom-v2.md#sensor-mounting-hardware).

### 10.1 Fix the pan servo and base

Print one [rear-exit P13 STL](../../cad/out/stl/camera_pan_base_rear_exit_s1.stl) with the broad foot flat as exported. The [editable STEP](../../cad/out/step/camera_pan_base_rear_exit_s1.step) uses the same bed orientation. The revised pocket turns the pan servo 180° around its output shaft. The four chassis fixings and the moving joints in steps 10.2 and 10.3 are independent of this cable exit. The raised tie saddle faces the drive battery.

1. With actuator power disconnected, remove the horn’s centre screw and lift the yoke and horn together if swapping an assembled head. Release the old tie, remove the pan servo and unbolt P13. Load the two M2 nuts from below into the new base’s hex pockets before bolting it down.
2. Hold the servo with its shaft up and toward the robot’s nose, lead end toward the battery. Lay the insulated lead into the open slot beside the rear flange seat, slide it to the center of the rear window and lower the servo. The plug stays outside the base. Check that both flanges sit flat. Fit the two V3 M2×10 screws and washers into the nuts and check that their tips clear the wire.
3. Attach P13 using four V1 M3×16 sets: **rows 1 and 3 from the chassis front, column 7 inward from each side**, X=+96/+80, Y=±24. Stack: **head → washer → base 4 → chassis 6 → washer → nyloc**. The base projects forward; the pan axis is X=108, **8 mm ahead of the chassis front**. Install the nuts before other front-bay equipment obstructs them.
4. Lay the wire straight back across the raised saddle. Thread the V8 tie sideways through the tunnel above the chassis and close it loosely over the jacket. Bring the mating three-pin servo harness up to the plug, leaving enough slack to unplug it by its housing. Seat the deck and check that neither it nor the battery strap touches the plug. Hand-sweep the head, then snug the tie without flattening the lead.

### 10.2 Join the swivel to the pan servo

![One-piece rotating base and close-up of washers retaining the horn](figures/P14-integral-seat-assembly.png)

1. With power off and the yoke off the servo, drop the straight horn into the pocket from **inside the U**, with its splined socket facing down. Both arms sit on the pocket ledges.
2. Insert two M2×10 screws **from underneath** into the holes beside the arms. Inside the U, fit a Ø4.5 mm washer and a plain M2 nut to each screw. Each washer sits on a printed ledge and overlaps one edge of the horn. Snug the nuts and check the horn stays captured when the yoke is inverted. All the small holes in the horn arms remain free.
3. Seat the assembly on the centred pan servo in P13. Install the supplied centre screw from above directly into the servo through the horn. Confirm full spline engagement and that the yoke clears the stationary case, P13 and wires. Perform this check before adding the cradle.

The arm shoulders transmit pan torque and the centre screw holds the horn on the shaft. With the robot upright, the weight of the yoke and camera bears on the horn tips through the two washers. When the yoke is lifted, its lower pocket ledges bear against the undersides of the tips. The joint is under review after difficulty locating the seat and fasteners on the print. CAD covered pan −90° to +90° at three seated heights. Both washers retained overlap in 712 sampled positions permitted by the pocket. The fit needs checking with the actual horn, especially the arm thickness (model range 1.4–2.65 mm), seating on the stock spline and clearance below the yoke. Powered limits remain a bench check.

### 10.3 Fit the tilt mechanism and camera

![One-piece P15 cradle with the integral pocket empty and with the straight horn seated](figures/P15-integral-seat-assembly.png)

1. Before fitting the camera, set the tilt servo to its intended neutral position and disconnect power. Seat the straight two-arm horn on its spline and attach it using the supplied centre screw.
2. Bring the pocket in the motor side of P15 over the horn. The two arms nest in the shaped pocket. Hold the servo and cradle together during installation. The inner opening clears the screw head.
3. Lower the pair into the open P14 from above. Align the passive ear with the yoke pivot. The servo tabs sit inside the driven wall with the lead exiting outside.
4. The cradle becomes captive when both the servo retainer and passive pivot are installed. After fitting them, move P15 gently across its side play and confirm both arms stay in the pocket, take up rotation in either direction, and clear the stationary gearbox. Keep the PCB off for this check. CAD covered −45° to +30° tilt and the 1.5 mm of nominal side travel on the 4.5 mm sleeve. Actual seating depth, print tolerance and free ribbon travel remain bench checks.

5. Lower the retainer inside the U, open end first. Seat its hooks over the posts and its legs over both tabs. Fit two M2×10 screws below the servo, each with a 0.5 mm washer under the head inside the U. Fit a washer and plain M2 nut to each on the outside and snug evenly.
6. Reuse the freely running [4.5 mm pivot sleeve](../../cad/out/stl/camera_pivot_bush_4p5_trial.stl) and its washer stack if already fitted. For the nominal 4.5 mm sleeve, fit the M3×16 from outside with three 0.5 mm washers under the head, followed by the 4 mm yoke wall, sleeve through the Ø5.3 mm ear, one 0.5 mm inner washer and M3 nyloc. The stationary faces clamp the sleeve and leave the 3 mm ear free. Keep extra washers outside the yoke.
7. Hold the inner nyloc from below with a slim 5.5 mm open-end spanner and turn the outside screw. Check nylon-ring engagement and axial play. Check a newly printed sleeve for free rotation under clamp load on the bare carrier before coupling it to the servo.

8. Attach Camera Module 3 Standard to P15's **four integral 8 mm posts**, lens forward and CSI connector downward. Use four V4 M2×16 screws from the camera side, Ø4.5 × Ø2.2 × 0.5 nylon washers against the PCB, and matching washers/M2 nuts behind the cradle. Nominal thread projection is about 1.3 mm using the drawing's 1.12 mm board allowance. Check that the tilt centre-screw head clears the PCB. Open the CSI latch and fit the ribbon while connector access is clear; do not place the PCB directly against the rear plate.

**Physical build, 12 December 2026.** The camera board sits flush against the modified P15. The four posts were removed, and there are no separate spacers. The shorter screws passed through the camera board but could not reach the nuts through the original posts. The longer screws tried stopped at the board. M2 is the smallest size in the available assortment. Step 8 gives dimensions for the original CAD stack. The screw size for the physical camera mount remains unconfirmed.

The candidate tilt axis is Z=72. CAD checks cover nominal tilt −45..+30, but horn fit, electrical limits and the real ribbon sweep still require qualification. Check the head leads below before powered motion.

### Route the head leads

**Pan (W14):** follow the rear window and saddle in step 10.1. The pan-servo body stays fixed to P13, so its wire can stay with the chassis. **Tilt (W15):** its servo rides on P14. Leave enough slack where its lead crosses from the turning yoke to the chassis for the full intended pan sweep. Allow the camera ribbon to move through both pan and tilt, and route it separately from the servo leads. The controller and servo supply connections are shown in [step 11.1](#111-connect-the-camera-servo-controller).
Check the loose ribbon and tilt lead over the actual usable travel with the mechanism unpowered. Set electrical endpoints short of binding during commissioning.

## 11. Install and inspect the power hardware

### 11.1 Connect the camera servo controller

The Pi commands pan and tilt through a three-pin servo controller. The controller is confirmed as PCA9685. Check this particular board’s VCC, V+, GND, SDA, SCL and output-pin markings before wiring. Check the [slotted trial plate](pca9685-mount-trial.md) against the board and its plugged-in leads under the drive tray. Use a retained, insulated bench support until the fit passes.

![Pi I²C control, separate controller logic and 5 V servo rail, and two three-pin servo outputs](figures/v2-servo-power.svg)

1. With the 5 V supply off and both servos unplugged, connect Pi **3.3 V** to controller **VCC** (logic), Pi **GND** to controller **GND**, Pi GPIO2/SDA1 (physical pin 3) to **SDA**, and Pi GPIO3/SCL1 (physical pin 5) to **SCL**. The IMU and audio HAT also use I²C; scan and check the actual addresses before combined operation. [Controller pinout](https://learn.adafruit.com/16-channel-pwm-servo-driver/pinouts)
2. The intended path is **TalentCell USB-C 5 V output → Pi**, then a Pi **5 V header pin → reachable inline servo cutoff → PCA9685 V+**; Pi ground provides the shared return. VCC powers controller logic; V+ powers the servos. Use a rated connector and wire, verify HAT/header access, and measure the combined Pi and two-servo load before mobile use. The TalentCell's listed 5 V/5 A USB-C rating alone does not qualify this shared path. Do not put servo power on Pi 3.3 V or a GPIO signal pin. [TalentCell specifications](https://www.yabopower.com/empowering-modern-mobility-introducing-the-new-12v-7000mah-lithium-ion-battery-pack) · [Pi 5 supply requirements](https://www.raspberrypi.com/documentation/computers/getting-started.html)
3. Check the signal/positive/ground order printed beside each output against the **actual servo plug**. Plug the fixed pan servo into channel **0** and the moving tilt servo into channel **1** with power off. The pan cable exits P13's rear saddle; the tilt cable needs slack through the full pan sweep. Keep both clear of the CSI ribbon and pivot. Record the actual connector orientation and channel map.
4. With the servos still unplugged, measure the controller's VCC and V+ against its ground, then measure 5 V at both empty output power pins and check polarity. Confirm the servo cutoff removes V+ while the Pi remains running. Continue with [G2 and G3 commissioning](commissioning-v2.md#g2--verify-power-and-independent-cutoff) before connecting and moving either servo.

### 11.2 Connect drive power

For bench work, use the current-limited supply's reachable output switch. The original ROBOTIS battery died; the replacement candidate is a 3S pack with an XT60 main connector. For battery operation, use a correctly polarized matching XT60 pigtail, then run battery positive through a main fuse near the pack, a reachable DC on/off switch and the drive fuse to OpenRB Terminal VIN. Battery negative returns to OpenRB GND. Use the pack's main XT60 plug, not its balance connector. Check actual connector polarity before mating the harness and set the OpenRB jumper for Terminal VIN. **Do not connect the full pack to the XL430 drive branch yet:** the 3S pack reaches 12.6 V fully charged, above the XL430's stated 12.0 V maximum; select and qualify drive-side voltage conditioning first. Size the switch, fuse and wire for the actual pack voltage and drive load, including startup. The 5 V bank plugs into the Pi; the candidate servo feed comes from the Pi 5 V header as described above. [Power diagram](hardware-v2.md#power-and-signal-connections)

## 12. Close the deck and commission

1. Disconnect USB and both supplies and remove the packs. Route the two XL430 leads inboard to the OpenRB, separate them from the camera ribbon and leave service slack. Finish all underside work. Remove P12 and the rear adapters before sliding out the Pi plate by reversing [step 8](#8-fit-the-pi-5-and-rear-boards). Leave the P11 frames and the 12 mm standoffs on P6.
2. Seat P6 with the four Pi standoff screw heads in the beam recesses. At the [ten holes from step 7](#7-prepare-the-upper-deck), fit **M3×20 socket head → washer → 4 mm P6 → 10 mm beam → washer → nyloc below**. Hold the nuts from the side and snug evenly. Verify nylon engagement, deck seating and cable clearance before refitting the adapter plates and bridge.
3. Strap both disconnected packs in place. Check each can be removed while the other stays strapped. Release its two straps, lift it about 3.5 mm over the low stops and slide it straight back. Stop at any snag. Refit and restrain both, check plug access and hand-turn both tracks. Check the forward strap under P5, head sweep, wiring and any canopy for rubbing. The [fit checks](lengthwise-batteries.md#what-was-checked) cover nominal geometry only. Keep the 3S drive connection on hold as specified in step 11.2.

Proceed through [v2 commissioning G0–G6](commissioning-v2.md). Finish a run by commanding zero motion and switching off actuator power before stopping recorders and shutting down the Pi.
