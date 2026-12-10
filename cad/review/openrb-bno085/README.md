# Skala replacement board mounts

Print one [OpenRB-150 plate](openrb150_mount.stl) and one [Adafruit BNO085 plate](bno085_mount.stl), in millimetres at 100%, flat face down with bosses up. Both have a continuous bed face around the centre window and vertical holes. No support is designed in. The existing deck and its four 12 mm M3 P9 standoffs can be reused. The old P9 plate comes off.

![Board positions on the deck and the two exported prints](placement.png)

| Print | Size | Board fixing pitch along robot X × Y | Board hardware |
| --- | --- | --- | --- |
| OpenRB-150 | 90 × 30 × 13 mm | 61.50 × 20.50 mm | Board hardware pending. In the 2026-12-09 bench check the available M2 screw did not pass through the bare PCB. The printed bosses have 2.4 mm bores and provide 9 mm underside clearance. [Bare-board fit check](../../../docs/assembly/assembly-v2.md#mount-the-openrb-150) |
| Adafruit 4754 BNO085 | 50 × 30 × 8 mm | 17.78 × 20.32 mm | 4 × M2×12 through screws with Ø4 mm maximum heads and 4 M2 nuts. Nylon is suitable for the stationary fit check and avoids steel hardware beside the magnetometer. The bosses give 5 mm underside clearance. |

## Fit on the deck

1. With power disconnected, use the deck on the bench. Robot +X is forward and +Y is left. The previous P9 pattern is 80 mm front-to-rear by 64 mm across. The OpenRB plate takes the two **left** columns at (−104, +32) and (−24, +32) mm. The IMU plate takes the **rear-right** column at (−104, −32). Move the former **front-right** column from (−24, −32) to (−64, −32), five grid spaces toward the rear. Check the 40 mm fastener spacing and washer seating on the physical deck.
2. Leave the OpenRB off the plate until its board fastener passes the bare-board fit check. Its USB-C end faces the rear and its terminal block faces forward. Fit the IMU to its four bosses with its M2 nuts under the plate. Point the engraved triangle forward and put the silkscreened VIN/GND/3V/SCL/SDA/INT header row on that edge. The two STEMMA QT sockets then face left and right.
3. Fasten the plates to their columns with four M3×8 screws and Ø7 × 0.5 mm washers. Reuse the corresponding four M3×8 screws and washers below the deck. The deck holes, 3.4 mm plate bores and washer seats were checked against the deck STEP. The four board fasteners on each plate are accessible before installing it.
4. Check head seating, underside pin clearance and both real cable routes before tightening. Plug in USB-C, the motor leads and the intended QT lead with the robot unpowered. Check removal and cable bend with the shell and Pi hardware in their installed positions. The fit test does not qualify magnetic heading or powered operation.

## Geometry and verification

The OpenRB model used here is the **ROBOTIS OpenRB-150 with the standard terminal block**. ROBOTIS specifies the 66 × 25 mm outline. Its downloadable STEP could not be retrieved. The 61.50 × 20.50 mm fixing pitch was measured between four standoffs in the published MAGPIE mating plate and cross-checked against the ROBOTIS pinout layout. The OpenRB collision checks use PCB and connector-access envelopes. [ROBOTIS manual](https://docs.robotis.com/docs/parts/controller/openrb-150/) · [Mating plate CAD](https://github.com/correlllab/magpie_assembly/blob/030623ad803ebec607601f203eb9537d0ac3f177/CAD/Bottom%20Base.stl)

MAGPIE's assembly guide specifies four M2 screws for its OpenRB-150. Skala's available screw stopped at the bare PCB. The fit on this build depends on the actual screw diameter and the finished corner holes. [MAGPIE assembly, step 8](https://github.com/correlllab/magpie_assembly/blob/main/Documentation/assembly.md#step-8--install-the-openrb-150)

Adafruit’s Eagle layout specifies four 2.50 mm board holes on a 20.32 × 17.78 mm pattern. Its 4754 populated STEP, rotated 90° on the plate, had zero solid interference with the plate, four M2 shanks and Ø4 mm heads. [Adafruit PCB layout](https://github.com/adafruit/Adafruit-BNO08x-PCB) · [Adafruit mechanical CAD](https://github.com/adafruit/Adafruit_CAD_Parts/tree/main/4754%20BNO085%20STEMMA%20QT)

The [validation record](validation.json) includes the STL hashes, robot-frame hole centres, bore counts in three mesh sections and installed-geometry checks. The reserved connector space includes 30 mm rearward at USB-C, 15 mm forward at the terminal, 19 mm above the motor-connector region and 18 mm outward at each QT socket. Actual plug sizes, cable bends, printed tolerances and physical retention await a bench fit.

Rebuild from the repository root with `.venv/bin/python cad/replacement_board_mounts.py`. Regenerate the placement image with `.venv/bin/python cad/preview_replacement_board_mounts.py`.
