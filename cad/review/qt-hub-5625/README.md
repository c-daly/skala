# Skala • Adafruit 5625 hub mount

Use the [US Letter template](fit.pdf) to check the fit first. The [STL](skala_qt_5625.stl) is the only part to print. The [STEP](skala_qt_5625.step) is editable. The [assembly reference](installed_reference.step) shows the hub on the right LiDAR frame.

![Right side and paper template](fit.png)

## What changes

The [passive hub](https://www.adafruit.com/product/5625) joins the same four lines that previously met at the PCA9685. Each device gets its own lead. The controller stays beside the camera, so the existing pan and tilt leads stay on 0 and 1. There is no link to run directly from the IMU to the PCA. The hub provides neither electrical isolation nor protection against miswiring.

**Keep power disconnected for the entire fitting.** Leave the smoked IMU out of the system. Check the old harness, connectors and adjacent boards for damage before considering a replacement. The cause of the smoke and the condition of the other electronics remain unresolved.

## Cable fit

Looking forward from behind Skala, try the outside face of the **right front LiDAR upright**, above the main deck. Use string with a loose bend at each socket. Compare the marked string with the actual lead, including the length needed to grip each connector. The hub ports are interchangeable. Using alternate sockets leaves finger room.

| From rear to front on the right | Single cable | Example path | Nominal extra length |
|---|---|---:|---:|
| Replacement IMU | [200 mm QT to QT](https://www.adafruit.com/product/4401) | 169 mm | 31 mm |
| Pi via the stacking header | [OzzMaker adapter and included 200 mm lead](https://ozzmaker.com/product/raspberry-pi-qwiic-connector-and-cable/) | 149 mm | 51 mm |
| PCA9685 upright control header | [150 mm QT to female sockets](https://www.sparkfun.com/flexible-qwiic-cable-female-jumper-4-pin.html) | 128 mm | 22 mm |

These are estimates for the lengthwise battery frame and a **right-side upright header**. Route the PCA cable forward of the lower support, then up to the outer face of the hub. If the upright header is on the left, try the paper pattern there and check USB access and all three lengths afresh. A short lead should never pull on a pin. Slide the mount, reroute the cable or use a longer one-piece lead. Keep the small plugs accessible, support the wires separately, and keep clear of the camera ribbon, pan and tilt motion, battery removal path and tracks.

## Fit and fasten

1. At actual size, the scale bar measures 50 mm. Center the narrow stem over the 8 × 8 mm upright. The template cross goes about 5 mm above the main deck's upper surface. Allow for the board and plugs projecting beyond the paper.
2. Print one 34 × 65 × 9 mm bracket, flat back on the bed, bosses up. Try 0.2 mm layers. Check that the four rear hex pockets and the small through holes are clear of bridging strands.
3. On the bench, seat four plain M2 nuts (4 mm across flats, 1.6 mm thick) in the back. Set the hub on the bosses, sockets outward, and use M2 × 10 mm pan heads and 0.5 mm insulating washers, outside diameter at most 4.5 mm. Tighten gently. Check full nut engagement, clearance at the LED, no board flex and no screw projecting beyond the back.
4. With the plate against the outside of the post, wrap one 2.5 mm wide cable tie around the upright through each pair of slots. Put the locks away from the plugs. Snug the two ties without crushing the post. Support the bracket when pulling a connector by its housing. Check for sliding, rocking and chafing.

## Connection checks before any power

The two headers on the [Adafruit PCA9685 reference board](https://learn.adafruit.com/16-channel-pwm-servo-driver/pinouts) are duplicates. Confirm the actual markings on the installed board first. Use only the accessible row for **GND, VCC (3.3 V logic), SDA and SCL**. Leave the blocked row empty and the pins straight. Keep the servo power terminal **V+** separate from VCC and the hub. The Pi adapter must align with physical pins 1 through 6 on the HAT, in the correct orientation. Check seating and clearance above it before securing the harness. The [BNO085 QT socket](https://learn.adafruit.com/adafruit-9-dof-orientation-imu-fusion-breakout-bno085/pinouts) accepts the keyed IMU lead. Verify connections by labels and pinout, never by insulation color alone.

## Verification scope

Rebuild the CAD and [checks](checks.json) in the Skala checkout with `.venv/bin/python cad/qt_hub_5625.py`. The [Adafruit board drawing](https://github.com/adafruit/Adafruit-Qwiic-Stemma-QT-5-Port-Hub-PCB/blob/main/Adafruit%20Stemma%20QT%205%20Port%20Hub.brd) gives 20.32 × 12.70 mm hole spacing and 2.5 mm drills. The model assumes 1.6 mm PCB thickness. The right P11 side frame uses the 75 mm deck underside in the [lengthwise layout](https://github.com/c-daly/skala/blob/main/docs/assembly/lengthwise-batteries.md).

The CAD checks the printed solid, M2 stacks, straight plug paths and tie openings. The cable estimates use assumed endpoint positions and bends against simplified obstacles. Print tolerance, tie grip, actual cable bends, connector clearance, HAT adapter fit and cover fit are unverified. This is an unpowered trial for the uncovered chassis.
