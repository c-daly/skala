# Two-battery deck fit articles

> **Earlier crosswise trial.** Use the [lengthwise fit set](lengthwise-batteries.md) for the next bench check. The eight foot screws here land in chassis openings. The front tray slots run into the mounting holes and the four tray washers overlap the lips. Keep the two sets separate.

Updated 2026-12-13. These are printable **fit articles**, not a load-rated mobile installation. The [CAD source](../../cad/two_battery_deck.py) uses the retained chassis, deck and track-bracket geometry. [Top and side placement drawing](figures/two-battery-deck-fit.svg).

## Placement and parts

The TalentCell PB030201-35 supplies the Pi and two camera servos through its USB-C 5 V output. The replacement 3S XT60 pack supplies the OpenRB/XL430 drive branch through the separately specified protection and switching. The [TalentCell manufacturer](https://www.yabopower.com/empowering-modern-mobility-introducing-the-new-12v-7000mah-lithium-ion-battery-pack) lists a 162 × 84 × 28.7 mm body and USB-C 5 V/5 A output. The [listed drive-pack dimensions](https://www.meilleurs-5.fr/lipo-3s-2200mah) are about 105 × 32.2 × 23.5 mm, with ±2 mm tolerance; measure the owned pack, its leads and both connectors.

| Printed item | Quantity | Placement and purpose |
| --- | ---: | --- |
| [TalentCell center rail](../../cad/out/stl/talentcell_center_rail.stl) | 1 | X=−126..−30, Y=−6..+6, Z=0..13. End stops locate the pack front and rear. |
| [TalentCell left](../../cad/out/stl/talentcell_rail_L.stl) and [right rail](../../cad/out/stl/talentcell_rail_R.stl) | 1 each | Y=±64 mm. Support the case near its long edges; low guards near the rear corners limit sideways movement while leaving the middle of either port end open. |
| [Main-deck left](../../cad/out/stl/deck_side_support_L.stl) and [right side support](../../cad/out/stl/deck_side_support_R.stl) | 1 each | Posts at X=−28/+20, Y=±40 mm; rearward upper beams support the retained P6 deck at underside Z=75 mm. An optional tie hole in each support is only for a motor lead that actually reaches with slack. |
| [Drive-pack subdeck](../../cad/out/stl/drive_battery_subdeck.stl) | 1 | X=−68..+52, Y=±32, top Z=39 mm. Low lips locate the drive pack; rear center stays open for leads. Two removable straps provide vertical retention. |
| [Subdeck spacers](../../cad/out/stl/subdeck_spacer.stl) | 4 | 36 mm tall at X=−24/+16, Y=±24 mm. The forward pair clears the PCA9685 plate. |

With the three rails installed, the nominal TalentCell body is X=−120..−36, Y=±81, Z=3..31.7 mm: **20 mm of case overhang** behind the chassis. The rail extends 26 mm behind it. The drive pack lies X=−60.5..+44.5, Y=±16.1, Z=39..62.5 mm. There is 4.3 mm nominal vertical separation between TalentCell and subdeck underside, and 12.5 mm from the listed drive-pack top to the raised main-deck underside. These figures omit case tolerance, pad, lead exit and loaded deflection; measure all four before calling the fit complete.

## Hardware for one set

| Joint | Hardware |
| --- | --- |
| Three TalentCell rails to chassis | 9 M3×16 countersunk screws, 9 Ø7 × Ø3.2 × 0.5 washers, 9 M3 nylocs. The screw heads sit flush in the rails; nuts and washers are below the chassis. |
| Two main side-support feet to chassis | 8 M3×16 socket screws, 16 of the same washers, 8 M3 nylocs. Each screw passes through a 4 mm printed foot and 6 mm chassis. |
| Raised main deck to two support beams | 10 M3×20 socket screws, 20 washers, 10 M3 nylocs. Screws go down through the 4 mm deck and 8 mm beam; nuts are accessible below the beam. |
| Subdeck and four spacers to chassis | 4 [M3×55 socket screws](https://www.hardwarespecialty.com/Product/952990), 8 washers and 4 M3 nylocs. Insert each from below through the 6 mm chassis, 36 mm spacer and 3 mm subdeck. About 5 mm nominal thread remains above the nut, outboard of the drive-pack body; cover any sharp tip. |
| Battery retention | Two 10 mm wide removable hook-and-loop straps through the chassis's existing rear strap slots for TalentCell; two removable straps through the four subdeck slots for the 3S pack. Use non-slip, non-abrasive padding without compressing either case. Measure required strap lengths on the assembled parts. |

The 5 V battery's 1 mm nominal side-guard clearance is deliberately close. Do not force the pack between guards. Check that its USB-C plug, switch/display and charging access remain clear. If the real case or cable interferes, revise the guard position in CAD and re-export before use. The 3S pack needs separate lead bend and XT60 access checks; do not trap its balance lead.

## Assembly and fit sequence

1. Disconnect both batteries. Remove the original rear 60 mm deck columns if fitted. The P7 wire-restraint posts were not installed and are not part of this arrangement.
2. Print one of each handed side support, three rails, one subdeck and four spacers at 100%. The supports are exported on their broad XZ faces; the other pieces are exported flat. Deburr the holes and check the printed fit against loose M3 screws before installing packs.
3. Bolt the three rails at X=−96/−72/−48 and Y=−64/0/+64 mm. The countersunk heads face up and must finish below the battery-contact surface. Fit the TalentCell without straps first. Check the 20 mm overhang, side clearance, rear connector and extraction path. Fit two 10 mm straps through the existing rear chassis slots at X≈−63, Y=±22 mm. The two straps can sit side by side along the 30 mm slot length. Tighten only enough to prevent lift and sliding.
4. Bolt the two main supports through their feet at X=−16/−8/0/+8, Y=±40 mm. The front feet point rearward so their fasteners clear the existing PCA9685 trial plate at X=+48, Y=±32 mm. The posts sit 12–20 mm from these bolt axes, leaving room around the nuts. Check that the feet do not pinch the TalentCell. The old 60 mm columns are replaced; the main deck will be 15 mm higher.
5. Install the four subdeck spacers at X=−24/+16, Y=±24 mm. The forward pair is shifted rearward to clear the PCA9685 plate. Set the subdeck on them and insert four M3×55 bolts from below; fit top washers and nylocs. Fit the 3S pack with its leads exiting through the open rear center, then thread and tighten its two straps without deforming the soft case. Verify that it can be unplugged and removed for charging.
6. Set the retained P6 deck on the side beams. Attach it at X=−96/−64/−8/+8/+32, Y=±40 mm using the ten M3×20 sets. Check nut access below the beams and confirm the deck cannot rock. Recheck upper-board, LiDAR, shell, camera-cable and drive-lead clearances at the **new Z=75 mm underside**; their older absolute-height drawings do not validate this raised stack.
7. With power off, hand-turn both tracks and move the camera through its full intended sweep. Check that neither battery, strap nor lead can enter a track or moving joint. Measure pack and deck motion while gently tipping the chassis in every direction. Mobile operation requires a measured loaded fit and a battery-specific retention check.

The new support tie holes are optional guide points. The previous motor-lead posts were unusable because the leads did not reach the OpenRB with sufficient slack. Route the actual factory leads to the controller before closing a tie; do not assume the tie holes solve that length limit.

The CAD fit check includes the existing [PCA9685 trial mounting plate](../../cad/out/stl/pca9685_mount_trial.stl), its chassis spacers, the installed subdeck spacers, and a 7 mm diameter clearance envelope above each main-support foot bolt. These are nominal printed geometries. Fit the owned PCA9685 board and its plugs, then check screwdriver access and lead bend clearance on the assembled chassis before using the mounts.
