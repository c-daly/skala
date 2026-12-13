# PCA9685 chassis mount trial

The current build uses a PCA9685 camera-servo controller. The existing printed board adapters do **not** provide its mounting pattern: the former converter plate has widely different PCB-hole positions, and the OpenRB plate's 61.5 × 20.5 mm pattern does not match the published PCA9685 examples. Reuse the **two existing lower-chassis holes** at robot X=48 mm, Y=±32 mm with this new plate and its two spacers. Do not print the former converter plate for this board.

## Print files

- [Slotted PCA9685 trial plate](../../cad/out/stl/pca9685_mount_trial.stl) · [editable STEP](../../cad/out/step/pca9685_mount_trial.step)
- [4 mm spacer](../../cad/out/stl/pca9685_mount_spacer_4mm.stl) ×2 · [editable STEP](../../cad/out/step/pca9685_mount_spacer_4mm.step)

Print the plate flat with its pads facing up. The flat underside and separate spacers print without supports. The plate is 40 × 76 mm and 3 mm thick, with four 4 mm raised PCB pads. Its four slotted PCB positions cover two **published reference patterns**, about 55.88 × 15.75 mm and 56.7 × 19.3 mm. Published board outlines are about 62–63 × 25 mm. These sources do not establish the actual owned board's dimensions or hole locations. [Adafruit fabrication print](https://learn.adafruit.com/16-channel-pwm-servo-driver/downloads) · [second PCA9685 board dimensions](https://www.nznelectronics.co.nz/products/pca9685-16-channel-servo-driver)

## Hand fit before installation

1. Measure the owned board's long and short hole spacing, four hole diameters, board outline and height under the PCB. Compare each with the printed plate. Every hole must land fully over a slot with a flat PCB corner on its pad; no solder joint or component may bear on the plate.
2. Put the board on the **loose** plate with its terminal block, servo headers and I²C pins accessible. Check M2 screws pass freely through the PCB holes and slots without drilling or forcing. Use four M2×12 screws, one small insulating washer against each PCB corner, and four plain M2 nuts under the plate. Do not tighten a corner that rocks or twists the board.
3. Attach two 4 mm spacers under the plate at its chassis holes. Use two M3×20 screws, four Ø7 × Ø3.2 × 0.5 washers and two M3 nylocs through the existing chassis holes. Verify the board nuts and solder joints clear the chassis and that the head, drive-battery strap, deck, plugs and full pan-lead route remain clear. Leave the deck removable until the wiring and servo sweep pass.

The CAD checks the two published hole patterns, printable mesh, existing chassis holes, reference PCB rectangles and adjacent modeled camera base/battery envelope. It does **not** verify the owned board, component height, plugged-in servo leads, wire bend, battery strap or actual print. Keep this part a fit trial until those checks pass. Regenerate the files with `UV_CACHE_DIR=/tmp/skala-uv-cache uv run python cad/pca9685_chassis_mount.py` from the repo root.
