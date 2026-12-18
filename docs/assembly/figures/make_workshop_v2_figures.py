"""Illustrate the v2 build from its installed CAD geometry. Run with the project venv."""
import argparse
from pathlib import Path

from make_camera_assembly_figures import cad_view, pan_horn
from make_s1_figures import Drawing, FIGURE_PARTS, cad_section, INK, MUTED, PALE
from make_upper_figures import outline
import lidar_display

from build123d import Align, Axis, Cone, Plane, import_step
import camera_pan_base_rear_exit as pan
import camera_pivot_bush_4p5_trial as pivot_trial
import camera_yoke_top_load as head
import lm2596_chassis_mount as buck_mount
import lidar_carrier_forward20 as forward
import lengthwise_batteries as battery
import pi5_adapter as pi
import replacement_board_mounts as rear
import sensors_s1 as sensors
import staged_base as base
import upper_s1 as upper


STEEL = (170, 182, 189)
FRAME = (147, 163, 175)
TRACK = (70, 75, 82)
MOUNT = (61, 142, 154)
PCB = (57, 137, 98)
CARRIER = (221, 157, 75)
BUCK = (245, 158, 43)
PAN_LEAD = (165, 66, 154)


def deck_boards():
    parts = [(pi.plate().translate((16, 0, 76)), MOUNT),
             (upper.pi_pcb().translate((0, -10, 0)), PCB)]
    columns = list(pi.BASE)
    for spec in (rear.OPENRB, rear.IMU):
        parts.append((rear.installed_mount(spec), MOUNT))
        board = rear.rounded_box(spec.pcb_size, spec.center, spec.board_z, 1)
        parts.append((board, PCB))
        columns.extend(spec.column_xy)
    parts.extend((upper.standoff(12, xy, 64), STEEL) for xy in columns)
    parts.extend((upper.ring(5, 2.7, 6, (*xy, 79)), STEEL) for xy in pi.BOARD)
    return parts


def bridge_parts():
    parts = sensors.sensor_static()
    parts["camera_base"] = pan.base()
    parts["pan_servo_envelope"] = pan.servo()
    parts["bridge_plate"] = forward.revised(parts["bridge_plate"], 134, 4)
    parts["interface_carrier"] = forward.carrier()
    return {name: (part.translate((0, -10, 0)) if "hat" in name else
                   part.translate((forward.SHIFT, 0, 0)) if name.startswith("interface_column") else part)
            for name, part in parts.items() if not (name.startswith("a1_") and "envelope" in name)}


def overview():
    d = Drawing("v2-complete", "Skala v2 assembled", "Mechanical assembly • front-right and right-side views", 1030)
    lower = base.assembly()
    for key in ("motor_battery_envelope", "compute_bay_envelope"):
        del lower[key]
    parts = [(shape, TRACK if "link_" in name or "motor_envelope" in name else FRAME)
             for name, shape in lower.items()]
    parts.extend((upper.standoff(60, xy, 0), STEEL) for xy in upper.DECK_COLUMNS)
    parts.extend(deck_boards())
    parts.extend(pan_lead_route())
    for name, part in bridge_parts().items():
        colour = (PCB if name == "audio_hat" else CARRIER if name == "interface_carrier" else
                  STEEL if "column" in name else TRACK if "servo" in name else MOUNT)
        parts.append((part, colour))
    parts.extend(lidar_display.parts().values())
    moving = sensors.moving_parts()
    yoke, bar = head.parts()
    parts.extend([(sensors.yaw(yoke, 0), MOUNT), (sensors.yaw(bar, 0), CARRIER),
                  (moving["tilt_servo"], TRACK), (moving["cradle"], MOUNT)])
    camera = import_step(str(pi.ROOT / "cad/vendor/raspberrypi/camera3_standard.stp"))
    camera = camera.rotate(Axis.Y, -90).rotate(Axis.X, 180).translate((sensors.PAN_X, 12.5, sensors.TILT_Z + 14.4))
    for solid in camera.solids():
        size = solid.bounding_box().size
        parts.append((solid, PCB if size.Y > 24 and size.Z > 22 else TRACK))
    project = cad_view(d, parts, (1.15, -1.45, .95), 20, 108, 762, 628)
    for point, y, title, detail in [
        ((8, 0, 196), 145, "RPLIDAR A1", "Four columns above the bridge."),
        ((34, -62, 136), 242, "Forward20 bridge", "Carrier hangs underneath."),
        ((-84, -32, rear.IMU.board_z), 339, "Rear board mounts", "BNO085 on the right. OpenRB\non the far side, to robot left."),
        ((20, -36, 86), 448, "Pi 5 and audio HAT", "Centered R2 plate below the scanner."),
        ((110, -20, 73), 543, "Camera Module 3", "Front pan base and top-loading yoke."),
        ((65, -136, -3), 644, "Fixed tracks", "Two modules on the retained chassis."),
    ]:
        d.label(*project(point), 826, y, title, detail)
    cad_view(d, parts, (0, -1, 0), 40, 740, 354, 224)
    d.text(435, 799, "Right side   /   front →", 20, bold=True)
    d.text(435, 840, "The camera sits ahead of the deck. Its pan lead exits the back of P13.\nThe PCA9685 mount awaits measurements of the actual board.\nCheck the camera leads, deck and battery strap before closing the deck.", 17)
    return d


def lidar():
    d = Drawing("v2-lidar-exploded", "Assemble the forward20 LiDAR fixture",
                "Rear oblique view • gaps enlarged to show the order of assembly", 1090)
    parts = bridge_parts()
    scene = [(base.body_parts()["existing_deck"], FRAME),
             (parts["bridge_left"], MOUNT), (parts["bridge_right"], MOUNT),
             (parts["bridge_plate"].translate((0, 0, 75)), MOUNT),
             (parts["interface_carrier"].translate((0, 0, 50)), CARRIER)]
    scene.extend((parts[f"interface_column_{i}"].translate((0, 0, 60)), STEEL) for i in range(2))
    scene.extend((parts[f"a1_column_{i}"].translate((0, 0, 91)), STEEL) for i in range(4))
    scene.extend((s.translate((0, 0, 115)), c) for s, c in lidar_display.parts().values())
    project = cad_view(d, scene, (-1.3, -1.6, .75), 36, 104, 615, 654)
    for point, y, title, detail in [
        ((8, 0, 306), 135, "Scanner", "Motor to rear. M3×10 and washer\nthrough each foot from above."),
        ((-34, -20, 248), 242, "Four 35 mm M3 columns", "M3×10 and washer from below the bridge."),
        ((-30, -55, 211), 349, "Forward20 bridge", "Four M3×16 sets join it to the side rails."),
        ((forward.X, -24, 186), 445, "Two 15 mm M2.5 columns", "At X = −24, Y = ±24 mm. M2.5×8\nand washer at each end."),
        ((-45, -24, 168), 557, "Forward20 interface carrier", "Orange part. Insulate and restrain the\ninterface PCB and its leads here."),
        ((48, -64, 108), 670, "P11 side frames", "Bolt the feet to the deck from below."),
    ]:
        d.label(*project(point), 698, y, title, detail)
    d.text(36, 793, "Cable path: scanner → interface PCB on the carrier → USB on the Pi. Check both plugs with the head installed.", 17)
    d.text(36, 853, "Carrier fasteners in section", 20, bold=True)
    d.rect(65, 907, 310, 12, "#b6dce0")
    d.rect(65, 976, 310, 10, "#eec580")
    for x in (98, 342):
        d.rect(x-11, 919, 22, 57, "#b8c7d1")
        d.line(x, 896, x, 936, width=4)
        d.rect(x-10, 893, 20, 7, "#899aa5")
        d.rect(x-16, 902, 32, 4, "#cdd6dc")
        d.line(x, 959, x, 999, width=4)
        d.rect(x-16, 987, 32, 4, "#cdd6dc")
        d.rect(x-10, 992, 20, 7, "#899aa5")
    d.text(432, 908, "From above: M2.5×8 → washer → bridge → column.", 18)
    d.text(432, 949, "Each 15 mm column takes a screw from both ends.", 18)
    d.text(432, 989, "From below: M2.5×8 → washer → carrier → column.", 18)
    return d


def boards():
    d = Drawing("v2-deck-boards", "Fit the three boards before the P12 top plate",
                "Rear view • P11 frames hidden to show the mounts • PCB outlines show placement", 995)
    parts = [(base.body_parts()["existing_deck"], FRAME), *deck_boards()]
    project = cad_view(d, parts, (-1.35, -.72, 1.45), 24, 97, 700, 445)
    for point, y, title, detail in [
        ((16, 32, 85), 173, "Pi 5   /   centered R2", "USB sockets toward robot left."),
        ((-64, 23, rear.OPENRB.board_z), 281, "OpenRB-150   /   rear left", "USB-C toward the rear."),
        ((-84, -32, rear.IMU.board_z), 386, "BNO085   /   rear right", "Engraved plate arrow forward."),
    ]:
        d.label(*project(point), 767, y, title, detail)
    for x, title, lines in [
        (34, "Pi 5", ["Bare board → 6 mm spacer → R2 plate.", "M2.5 through-fasteners. Check the", "two HAT joints against the seated HAT."]),
        (434, "OpenRB-150", ["PCB → integral 9 mm post → plate.", "Test screw fit in the bare PCB first.", "Fastener diameter remains open."]),
        (831, "BNO085", ["M2×12 → PCB → integral 5 mm", "post → plate → M2 plain nut.", "Fit all four before bolting down."]),
    ]:
        d.text(x, 570, title, 21, bold=True)
        d.text(x, 610, "\n".join(lines), 17)
    for x, spacer, through_bolt in [(110, "6 mm spacer", True), (510, "9 mm post", False), (908, "5 mm post", True)]:
        d.rect(x, 730, 132, 10, "#c2e2ce")
        d.text(x-12, 740, "PCB", 14, anchor="end")
        d.rect(x+45, 740, 42, 43, "#d4e1e6")
        d.text(x+98, 767, spacer, 15)
        d.rect(x, 783, 132, 15, "#b6dce0")
        d.text(x-12, 796, "Plate", 14, anchor="end")
        if through_bolt:
            d.line(x+66, 721, x+66, 819, width=4)
            d.rect(x+54, 718, 24, 8, "#8495a2")
            d.rect(x+52, 799, 28, 12, "#8495a2")
    d.text(34, 866, "The OpenRB fastener is omitted pending a free fit through the PCB.", 16)
    d.text(34, 920, "Each plate sits on 12 mm M3 deck standoffs. Fit an M3×8 and washer at each end of each standoff.", 18)
    return d


def servo_power():
    d = Drawing("v2-servo-power", "Pi-controlled camera servos",
                "PCA9685 logic and servo power have separate inputs. Confirm markings on the actual board.", 540)
    d.rect(42, 125, 220, 110, "#dcebef")
    d.text(152, 180, "Raspberry Pi 5", 21, bold=True, anchor="middle")
    d.rect(420, 125, 320, 228, "#dcebef")
    d.text(580, 161, "PCA9685", 24, bold=True, anchor="middle")
    d.rect(42, 299, 220, 82, "#f5e7d8")
    d.text(152, 338, "5 V battery", 21, bold=True, anchor="middle")
    d.line(262, 175, 420, 175, "#266992", 3)
    d.text(273, 165, "3.3 V VCC; SDA; SCL; GND", 15, "#266992")
    d.line(152, 235, 152, 299, "#9a412a", 3)
    d.text(166, 275, "USB-C", 15, "#9a412a")
    d.line(262, 220, 420, 245, "#9a412a", 3)
    d.text(273, 265, "Pi 5 V header → V+; shared GND", 16, "#9a412a")
    d.line(740, 208, 1135, 208, "#266992", 3)
    d.line(740, 293, 1135, 293, "#266992", 3)
    d.text(775, 195, "Channel 0 → pan servo (P13)", 19)
    d.text(775, 280, "Channel 1 → tilt servo (P14)", 19)
    d.text(42, 421, "Bank USB-C → Pi. Shared 3 A Pi + two-servo load and header feed remain unqualified.", 17)
    d.text(42, 456, "Measure VCC, V+ and output polarity before plugging in servos; keep a reachable V+ cutoff.", 17)
    return d


def trial_converter():
    """Trial 43 × 21 mm board on the printable mount at the X=48 grid row."""
    board = base.box((21, 43, 1.6), (48, 0, 11.8))
    for x, y in ((40, -15), (56, 15)):
        board -= base.cylinder(1.5, 3, (x, y, 11))
    return [
        (buck_mount.plate().translate((48, 0, 4)), MOUNT),
        *((buck_mount.spacer().translate((48, y, 0)), MOUNT) for y in buck_mount.CHASSIS_Y),
        (board, BUCK),
        (base.cylinder(5.5, 6, (48, 0, 12.6)), TRACK),
        *((base.cylinder(3.3, 8, (52, y, 12.6)), STEEL) for y in (-11, 11)),
        (base.box((4.7, 8, 4), (42, -8, 14.6)), (76, 119, 192)),
    ]


def converter_mount():
    d = Drawing("v2-lm2596-mount", "What the buck converter sits on",
                "Exploded trial mount for the common 43 × 21 mm board • printed parts in teal", 925)
    plate = buck_mount.plate()
    spacers = [buck_mount.spacer().translate((x, y, -12))
               for x, y in ((-17, -32), (17, 32))]
    board = base.box((21, 43, 1.6), (0, 0, 27.8))
    for x, y in ((-8, -15), (8, 15)):
        board -= base.cylinder(1.5, 3, (x, y, 27))
    parts = [(plate, MOUNT), *((s, MOUNT) for s in spacers), (board, BUCK)]
    p = cad_view(d, parts, (1.15, -1.45, 1.1), 29, 115, 666, 600)
    d.label(*p((0, 0, 28)), 745, 155, "LM2596 example board", "43 × 21 mm; check hole pattern before fitting.")
    d.label(*p((-8, -15, 6)), 745, 268, "Four raised board pads", "Slots accept two diagonal holes or four corners.")
    d.label(*p((0, -32, 2)), 745, 380, "Two chassis fixings", "Use existing holes at X=48, Y=±32 mm.")
    d.label(*p((17, 32, -10)), 745, 489, "Two 4 mm printed spacers", "Lift the plate for nut and solder clearance.")
    d.text(41, 746, "Board: M2×12 → nylon washer → PCB → 4 mm pad → 3 mm plate → plain M2 nut below.", 17)
    d.text(41, 790, "Chassis: M3×20 → washer → plate → 4 mm spacer → 6 mm chassis → washer → nyloc.", 17)
    d.text(41, 845, "Print one plate and two spacers. Test the actual board holes, terminal access and deck clearance before wiring.", 16)
    return d


def pan_lead_route():
    """Illustrate the fixed section from the case over the new rear saddle."""
    lead = base.box((29, 5, 2.4), (76.6, 0, 10))
    tie = base.box((2.5, 14.6, 6.7), (pan.SADDLE_X, 0, 8.75))
    tie -= base.box((4, 13.2, 5.2), (pan.SADDLE_X, 0, 8.8))
    return [(lead, PAN_LEAD), (tie, TRACK)]


def camera_parts():
    d = Drawing("v2-camera-parts", "Identify the camera head parts",
                "The rear-exit P13 uses the four original chassis holes. The yoke and cradle sit above the fixed servo.", 978)
    yoke, bar = head.parts()
    for x, y, title, parts, eye, detail in [
        (34, 116, "P13  /  rear-exit base",
         [(pan.base(), MOUNT)], (-1, -.85, .9),
         "Rear window and top slot beside the rear flange seat.\nSmall raised tie saddle faces the battery."),
        (632, 116, "P14  /  top-loading yoke and crossbar",
         [(yoke, MOUNT), (bar.translate((0, 0, 12)), CARRIER)], (.9, 1.4, .8),
         "Tilt servo drops into the open wall. Orange crossbar\ncloses it. The opposite ear carries the passive pivot."),
        (34, 533, "P15  /  camera cradle",
         [(sensors.camera_cradle(), MOUNT)], (1.3, .9, 1),
         "Four camera posts. The driven ear takes the horn bolts.\nThe plain-hole ear takes the pivot bush."),
        (632, 533, "P16  /  pivot bush",
         [(sensors.pivot_bush(), STEEL)], (.65, -1, .9),
         "The bush sits in the plain-hole ear at the tilt axis.\nUse the printed bush for the fit check."),
    ]:
        d.text(x, y, title, 20, bold=True)
        cad_view(d, parts, eye, x, y + 18, 505, 251)
        d.text(x, y + 304, detail, 16)
    return d


def camera_joint():
    d = Drawing("v2-camera-pan-assembly", "Assemble the rear-exit pan joint",
                "Exploded view at left. At right, the P13 base is shown from the chassis side.", 951)
    yoke, bar = head.parts()
    screw = sensors.cyl(1.2, 8, (sensors.PAN_X, 0, 175)) + sensors.cyl(2.1, 1.5, (sensors.PAN_X, 0, 183))
    parts = [(pan.base(), MOUNT), (pan.servo().translate((0, 0, 30)), TRACK),
             (pan_horn(92), CARRIER), (sensors.yaw(yoke, 0).translate((0, 0, 78)), MOUNT),
             (sensors.yaw(bar, 0).translate((0, 0, 78)), CARRIER), (screw, STEEL)]
    p = cad_view(d, parts, (-1.4, -.8, .78), 20, 117, 410, 675)
    for point, y, title in [
        ((108, 0, 184), 146, "Servo centre screw"),
        ((108, -24, 120), 298, "P14 yoke"),
        ((108, 7.5, 93), 436, "Pan horn"),
        ((105, -5, 53), 568, "Pan servo"),
        ((90, -23, 4), 704, "P13 base"),
    ]:
        d.label(*p(point), 415, y, title)
    d.text(653, 133, "Load the lead with the plug attached", 20, bold=True)
    p = cad_view(d, [(pan.base(), MOUNT)], (-1.25, -.8, .95), 627, 165, 535, 244)
    d.label(*p((87, -8, 16)), 803, 438, "Open loading slot")
    d.text(653, 484, "Lay the insulated cable into the slot beside the rear\nflange seat, then slide it into the straight rear window.\nLower the servo with the shaft toward the nose.", 16)
    p = cad_view(d, [(pan.base(), MOUNT), (pan.servo(), TRACK), *pan_lead_route()],
                 (-1.35, -.65, .65), 627, 557, 535, 205)
    d.label(*p((76, 0, 11)), 858, 788, "Tie over the lead", color="#823472")
    d.text(35, 838, "Fasten the horn to the underside of the yoke with two M2 bolts, washers and nuts. Seat the horn on the spline.\nFit the servo’s matching centre screw through the yoke opening. Verify spline engagement and screw reach on the actual servo.", 17)
    return d


def tilt_head_parts():
    """Installed printed geometry with simplified bought servo and fasteners."""
    yoke, bar = head.parts()
    # The horn is schematic: its spline and bolt pattern must match the servo.
    horn = sensors.cyl(3.5, 2.5, (0, 17, sensors.TILT_Z), "y")
    horn += sensors.box((23, 2.5, 4), (0, 18.25, sensors.TILT_Z))
    bush = pivot_trial.part().rotate(Axis.X, -90).translate((0, -24, sensors.TILT_Z))
    pivot_bolt = sensors.cyl(1.5, 16, (0, -29.5, sensors.TILT_Z), "y")
    pivot_bolt += sensors.cyl(2.8, 2, (0, -31.5, sensors.TILT_Z), "y")
    outer_washer = sensors.cyl(3.5, 1.5, (0, -29.5, sensors.TILT_Z), "y")
    inner_washer = sensors.cyl(3.5, .5, (0, -19.5, sensors.TILT_Z), "y")
    nut = sensors.cyl(3.15, 4, (0, -19, sensors.TILT_Z), "y")
    return [(yoke, MOUNT), (bar, CARRIER), (sensors.tilt_servo(), TRACK),
            (sensors.camera_cradle(), MOUNT), (horn, CARRIER),
            (bush, STEEL), (pivot_bolt, STEEL),
            (outer_washer, STEEL), (inner_washer, STEEL), (nut, STEEL)]


def tilt_cradle():
    d = Drawing("v2-tilt-cradle-assembly", "Fit the tilt cradle between the yoke arms",
                "Closeups at zero tilt • orange horn and gray fasteners are simplified bought parts", 990)
    parts = tilt_head_parts()
    d.text(42, 125, "Driven joint  /  servo pulled away", 21, bold=True)
    driven = [(sensors.camera_cradle(), MOUNT), (parts[4][0], CARRIER),
              (sensors.tilt_servo().translate((0, 22, 0)), TRACK)]
    p = cad_view(d, driven, (1.1, 1.55, .8), 32, 148, 533, 480)
    d.label(*p((0, 19, sensors.TILT_Z)), 335, 659, "Horn faces the servo", "Bolt to P15's slotted ear.", "#a64c13")
    d.label(*p((0, 41, sensors.TILT_Z)), 335, 745, "Tilt servo shaft", "It engages the fitted horn.")
    d.text(627, 125, "Passive side  /  bush and pivot bolt", 21, bold=True)
    p = cad_view(d, parts, (1.1, -1.5, .8), 621, 148, 539, 480)
    d.label(*p((0, -25, sensors.TILT_Z)), 785, 659, "4.5 mm trial sleeve", "Ear rotates on the fixed sleeve.")
    d.label(*p((0, -33, sensors.TILT_Z)), 785, 745, "M3 pivot bolt", "Clamp bush; check free tilt.")
    d.text(42, 846, "M3×16: three outer washers and one inner washer. Hold the inner nut; turn the head from outside.", 17)
    d.text(42, 886, "The camera PCB goes on the posts after both joints are checked. Verify actual tool, spline and screw fit.", 16)
    return d


def cradle_fastener_access():
    from camera_cradle_clearance import cradle, horn_hardware, axle, Z

    d = Drawing("v2-p15-horn-access", "P15 cradle fastener clearance study",
                "The supplied tilt horn has smaller arm holes. Its attachment is unresolved.", 720)
    body = cradle()
    d.text(35, 125, "1   Schematic horn with M2 bolts", 20, bold=True)
    horn = sensors.box((22, 2.5, 5), (0, 18.25, Z))
    for x in (-7.5, 0, 7.5):
        horn -= axle(1.5, x, 16, 21)
    hardware = [(horn_hardware(x), STEEL) for x in (-7.5, 7.5)]
    cad_view(d, [(body, MOUNT), (horn, CARRIER), *hardware],
             (1.1, 1.1, .6), 35, 150, 525, 368)
    d.text(36, 553, "The CAD uses 3 mm arm holes in a schematic horn.", 17)
    d.text(36, 581, "The supplied horn cannot take the M2 bolts shown.", 17)
    d.text(36, 609, "Keep the horn and cradle intact.", 17)

    d.text(608, 125, "2   Centre screw access through the pivot bore", 20, bold=True)
    shaft = axle(1.5, 0, -38, 12)
    head = axle(2.4, 0, 12, 14)
    parts = [(body, MOUNT), (horn, CARRIER), *hardware, (sensors.tilt_servo(), TRACK),
             (shaft, (176, 75, 38)), (head, STEEL)]
    cad_view(d, parts, (1.8, -.9, .5), 608, 150, 550, 368)
    d.text(608, 553, "Seat the horn on the servo. The orange driver shaft", 17)
    d.text(608, 581, "passes through the empty passive bore to the screw.", 17)
    d.text(608, 609, "The centre screw retains the horn on the servo shaft.", 17)
    return d


def tilt_connection():
    d = Drawing("v2-tilt-cradle-connection", "Attach the P15 tilt cradle to the P14 yoke",
                "Exploded print geometry above • fastener order for both tilt joints below", 1255)
    yoke, bar = head.parts()
    cradle = sensors.camera_cradle()
    servo = sensors.tilt_servo()
    parts = [(yoke, MOUNT), (bar, CARRIER), (servo, TRACK),
             (cradle.translate((0, 0, 28)), MOUNT)]
    p = cad_view(d, parts, (1.25, -1.25, 1.15), 35, 122, 635, 557)
    d.label(*p((0, 16, sensors.TILT_Z + 28)), 722, 163, "Slotted driven ear", "Horn bolts on its outside face, toward servo.")
    d.label(*p((0, -22, sensors.TILT_Z + 28)), 722, 263, "Plain-hole passive ear", "P16 fits through this ear before the M3 bolt.")
    d.label(*p((0, -26, sensors.TILT_Z)), 722, 371, "P14 passive pivot wall")
    d.label(*p((0, 19, sensors.TILT_Z)), 722, 456, "Tilt servo shaft", "Engage the fitted horn at the opposite wall.")
    d.rect(34, 713, 548, 452, "#f8fafb", "#d4dde3", 8)
    d.text(52, 751, "Driven joint  /  servo side", 21, bold=True)
    d.text(52, 788, "Inside P15", 16)
    d.text(510, 788, "P14 wall", 16, anchor="end")
    d.rect(203, 817, 25, 90, "#b6dce0")
    d.rect(265, 825, 25, 74, "#dd9d4b")
    d.rect(342, 837, 27, 50, "#899aa5")
    d.rect(369, 811, 112, 102, "#4e555d")
    d.line(102, 862, 362, 862, color="#4d6170", width=4, arrow=True)
    d.circle(99, 862, 8, "#aab7bf", "#4d6170")
    for y in (834, 890):
        d.line(175, y, 285, y, color="#8b5b25", width=2.5, arrow=True)
        d.circle(175, y, 5, "#dd9d4b", "#8b5b25")
    d.text(213, 936, "P15 ear", 15, anchor="middle")
    d.text(278, 936, "horn", 15, anchor="middle")
    d.text(425, 936, "tilt servo", 15, anchor="middle")
    d.text(52, 986, "First: two M2×10 bolts through P15's slots", 16)
    d.text(52, 1013, "clamp the horn to the ear with plain nuts.", 16)
    d.text(52, 1051, "Then: engage the horn on the servo spline.", 16)
    d.text(52, 1089, "The servo's own centre screw enters from", 16)
    d.text(52, 1116, "inside P15 along the arrow above.", 16)

    d.rect(618, 713, 548, 452, "#f8fafb", "#d4dde3", 8)
    d.text(636, 751, "Passive joint  /  pivot side", 21, bold=True)
    d.text(636, 788, "Outside P14", 16)
    d.text(1130, 788, "Inside P15", 16, anchor="end")
    d.line(657, 862, 990, 862, color="#4d6170", width=4, arrow=True)
    d.rect(672, 837, 20, 50, "#aab7bf")
    for x in (698, 706, 714):
        d.rect(x, 829, 6, 66, "#c3cdd2")
    d.rect(720, 817, 36, 90, "#b6dce0")
    d.rect(758, 832, 46, 60, "#aab7bf")
    d.rect(766, 817, 30, 90, "none", "#236493")
    d.rect(806, 829, 7, 66, "#c3cdd2")
    d.rect(825, 830, 33, 64, "#aab7bf")
    d.text(738, 936, "P14 wall", 15, anchor="middle")
    d.text(780, 962, "4.5 mm sleeve through P15 ear", 15, anchor="middle")
    d.text(636, 1013, "M3×16 head → 3 washers → P14 wall →", 16)
    d.text(636, 1040, "4.5 mm sleeve through P15 ear → washer →", 16)
    d.text(636, 1067, "M3 nyloc. Insert from outside P14.", 16)
    d.text(636, 1116, "Hold nut from the open front; turn the head.", 16)
    d.text(45, 1195, "Keep the camera PCB off until both joints are checked. Simplified bought hardware is not fit evidence.", 16)
    return d


def converter_placement():
    d = Drawing("v2-lm2596-placement", "Trial-fit the LM2596 on the lower chassis",
                "Deck removed in the main view. The orange board lies crosswise between the drive battery and camera base.", 1100)
    lower = base.assembly()
    landmarks = [(pan.base(), MOUNT), (pan.servo(), TRACK)]
    converter, lead = trial_converter(), pan_lead_route()
    parts = [(shape, (177, 185, 199) if name == "motor_battery_envelope" else
              TRACK if "link_" in name or "motor_envelope" in name else FRAME)
             for name, shape in lower.items() if name not in ("existing_deck", "compute_bay_envelope")]
    project = cad_view(d, parts + landmarks + converter + lead, (.45, -.85, 1.85), 18, 96, 750, 472)
    d.label(*project((0, 10, 26)), 784, 151, "Drive battery", "Gray block marks the battery space.\nKeep its strap slots accessible.")
    d.label(*project((42, -5, 14)), 784, 242, "Trial LM2596 mount",
            "Printed plate and spacers at X = +48 mm.\nConfirm the actual board matches its slots.", "#99520d")
    d.label(*project((115, 9, 24)), 784, 349, "Rear-exit P13 camera base", "Teal fixture at the nose. The converter\nsits behind it on the chassis plate.")
    d.label(*project((76, 0, 10)), 784, 452, "Short pan lead", "Purple lead runs straight back over the tie\nsaddle toward the servo harness.", "#823472")
    d.line(34, 582, 1166, 582, color="#d4dde3")
    d.text(34, 621, "With the deck seated", 21, bold=True)
    d.text(623, 621, "Rear exit on the replacement P13", 21, bold=True)
    detail = [(lower["existing_chassis"], FRAME), (lower["existing_deck"], FRAME),
              (lower["motor_battery_envelope"], (177, 185, 199))]
    detail.extend((upper.standoff(60, xy, 0), STEEL) for xy in upper.DECK_COLUMNS)
    side = cad_view(d, detail + landmarks + converter + lead, (0, -1, .08), 24, 651, 548, 204)
    d.label(*side((49, -18, 7)), 346, 877, "LM2596", color="#99520d")
    d.text(34, 928, "Two spacers lift the mount from the lower plate. The deck’s\nfront edge covers most of the board. Seat the deck and check\nclearance over the actual components, terminals and leads.", 16)
    close = cad_view(d, landmarks + lead, (-1.05, -.8, .85), 610, 638, 548, 238)
    d.label(*close((76, 0, 11)), 905, 892, "Rear tie saddle", color="#823472")
    d.text(623, 928, "Lead end faces the battery. Pass a tie sideways through\nthe raised saddle and around the insulated lead. Bring the\nmating servo harness up to the free plug with slack.", 16)
    d.text(34, 1033, "The board is a 43 × 21 mm reference; fit and cable-bend checks are still required on the actual module.", 16)
    return d


def battery_sled():
    """Plate and sled sections from installed CAD, with schematic M3 hardware."""
    d = Drawing("v2-battery-sled", "6.1   Fasten the empty TalentCell sled to P5",
                "Top view through the sled  •  Count rows from the front and columns from each side  •  Power disconnected", 1040)
    teal, blue, orange, violet = "#006d60", "#205f99", "#ad5400", "#75388c"
    plate = base.body_parts()["existing_chassis"]
    sled = battery.lower_sled()
    scale = 3.15

    def xy(x, y):
        return 315 - y * scale, 468 - x * scale

    d.text(315, 113, "FRONT   /   CAMERA", 18, bold=True, anchor="middle")
    d.text(315, 964, "REAR   /   USB-C", 18, bold=True, anchor="middle")
    outline(d, plate, -3, xy, PALE, "#a5b5c0")
    d.elements.append('<g fill-opacity="0.52">')
    outline(d, sled, 2, xy, "#aeebde", teal)
    d.elements.append('</g>')
    outline(d, sled, 5, xy, teal, teal)
    d.text(48, 142, "Row", 15, MUTED, True, "middle")
    rows = {x for x, _ in battery.LOWER_FIXINGS} | set(battery.SHELF_X + battery.FEET_X)
    for row in range(1, 26):
        x = 104 - 8 * row
        d.text(48, xy(x, 0)[1] + 5, str(row), 16, INK if x in rows else MUTED, x in rows, "middle")
    for y in range(-72, 73, 8):
        col = 10 - abs(y) // 8
        d.text(xy(0, y)[0], 142, str(col), 15, INK, col in (4, 6, 7, 10), "middle")

    def mark(px, py, color):
        if color == teal:
            d.circle(px, py, 9, teal, "white")
            d.circle(px, py, 3, "white", "none")
        elif color == blue:
            d.rect(px-8, py-8, 16, 16, blue, "white", 2)
        else:
            d.path(f"M{px} {py-11} l11 11 -11 11 -11 -11Z", orange, "white")

    for x, y in battery.LOWER_FIXINGS:
        mark(*xy(x, y), teal)
    for side in battery.SIDES:
        for xs, color in ((battery.FEET_X, blue), (battery.SHELF_X, orange)):
            for x in xs:
                mark(*xy(x, 48 * side), color)
    for x in battery.LOWER_STRAPS:
        left, y = xy(x, 46)
        right, _ = xy(x, -46)
        d.line(left, y, right, y, violet, 4, dash=True)
        for end in (left, right):
            d.line(end, y-13, end, y+13, violet, 5)
    d.line(568, 783, 568, xy(-146, 0)[1], width=1)
    for x in (-100, -146):
        d.line(558, xy(x, 0)[1], 578, xy(x, 0)[1])
    d.text(554, 885, "46 mm", 16, bold=True, anchor="end")

    d.line(598, 108, 598, 965, "#d4dde3")
    d.text(628, 126, "One of nine sled fixings", 22, teal, True)
    d.text(628, 156, "M3 × 16 stainless   /   90° flat head   /   16 mm overall", 17)
    # Clip the native XZ section around a centre-line hole. Rotate so +Z is up.
    centre = next(x for x, y in battery.LOWER_FIXINGS if y == 0)
    clip = base.box((11, 4, 12), (centre, 0, -1))
    for shape, fill in ((plate, "#d6e0e7"), (sled, "#aeebde")):
        local = (shape & clip).translate((-centre, 0, 0)).rotate(Axis.Y, 90)
        cad_section(d, local, 740, 335, 19, fill, INK)
    # A nominal Ø6, 90° head seats 0.4 mm below the Ø6.8 opening.
    d.rect(635.5, 190, 209, 50, "#448c80")
    d.rect(635.5, 240, 209, 19, "#ffe2af")
    d.path("M683 266.6 H797 L768.5 295.1 V570.6 H711.5 V295.1 Z", "#90a4b5")
    for x in (673.5, 770.4):
        d.rect(x, 449, 36.1, 9.5, "#ffd179")
    d.rect(687.75, 458.5, 104.5, 76, "#90a4b5", radius=5)
    d.rect(695, 509, 90, 19, "#445a72", radius=3)
    for y, line in ((215, "Battery case"), (250, "1 mm pad"), (312, "4 mm sled"),
                    (394, "6 mm P5 chassis"), (454, "One flat washer"), (498, "M3 nyloc"),
                    (558, "Thread past insert")):
        d.text(882, y+6, line, 17, bold=True)
    d.line(755, 277, 869, 277, teal, 2)
    d.text(882, 283, "Flush or recessed", 17, teal, True)
    d.line(792, 496, 869, 496, MUTED, 1)
    d.line(806.5, 454, 869, 454, MUTED, 1)
    d.line(769, 558, 869, 558, MUTED, 1)
    d.text(628, 608, "Check with a straightedge before adding the pad.", 18, bold=True)
    d.text(628, 636, "No washer under the head. No metal against the case.", 17)
    d.line(628, 659, 1166, 659, "#d4dde3")
    for y, color, title, detail in (
        (700, teal, "9 sled screws   ↓", "Row 12 at 7 / 10 / 7. Rows 21 and 24 at 6 / 10 / 6."),
        (773, orange, "4 tray posts   ↑   M3 × 55", "Rows 9 and 21, column 4 on both sides."),
        (846, blue, "8 frame screws   ↓   M3 × 16 socket cap", "Rows 6, 8, 23 and 24, column 4 on both sides."),
        (919, violet, "2 lower strap returns", "Front through both windows and under P5.\nRear under the overhanging sled only."),
    ):
        if color == violet:
            d.line(626, y-6, 653, y-6, violet, 4, dash=True)
        else:
            mark(639, y-6, color)
        d.text(668, y, title, 19, color, True)
        d.text(668, y+28, detail, 16)
    return d


def battery_supports():
    d = Drawing("v2-battery-supports", "6.1   Fit the tray first, then slide in the side frames",
                "Rear right view  •  Front to the right  •  P6, batteries, straps, tracks and wiring omitted for clarity", 940)
    items = battery.parts()
    hardware, _ = battery.check(items)
    parts = [(base.body_parts()["existing_chassis"], FRAME),
             (battery.pca.plate().translate((48, 0, 4)), (135, 102, 160))]
    for name, solid in battery.installed(items).items():
        color = ((45, 148, 130) if name == "talentcell_sled" else
                 (59, 107, 165) if name.startswith("deck_frame") else CARRIER)
        parts.append((solid, color))
    for name, solid in hardware.items():
        if name.startswith("beam"):
            continue
        # The clearance envelope reaches the sled surface. Show a seated
        # flat head here so the shaft is not mistaken for a raised head.
        if name.startswith("sled"):
            x, y, _ = solid.bounding_box().center()
            head = Cone(1.5, 3, 1.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
            solid = head.translate((x, y, 2.1))
        parts.append((solid, STEEL))
    for side in battery.SIDES:
        parts.append((battery.pca.spacer().translate((48, 32*side, 0)), (135, 102, 160)))
        for pos in base.G["fixed_mount_x"]:
            foot = base.bracket().translate((pos + base.G["module_robot_x"], 0, 0))
            parts.append((foot if side > 0 else foot.mirror(Plane.XZ), FRAME))
            parts.extend((p, STEEL) for key, p in base.fixed_hardware(side, pos).items()
                         if key.startswith("m3_"))
    cad_view(d, parts, (-.65, -1.6, .95), 24, 95, 716, 421)
    d.text(755, 138, "Four 40 mm posts", 20, "#99520d", True)
    d.text(755, 170, "Set the posts directly on P5.\nEach supports one tray ear.\nThe split end faces the rear.", 17)
    d.text(755, 266, "Two side frames", 20, "#205f99", True)
    d.text(755, 297, "Tie hole aft, ledge inward. Slide each\nfoot in above the bracket screws,\nthen lower it onto P5.", 17)
    d.text(755, 394, "Check both front corners", 20, bold=True)
    d.text(755, 425, "Only 0.5 mm nominal gap to the track\nbracket. Check the post, foot, washer\nand tool access before tightening.", 17)
    d.line(34, 524, 1166, 524, "#d4dde3")
    d.text(34, 558, "Three socket-cap joints", 21, bold=True)
    d.text(343, 558, "Flat washers in gold, one at each end. The long tray screws point up.", 17, MUTED)
    # Section stacks, drawn from the screw head toward the nut. Short stacks enlarged.
    def joint(x, title, color, up, scale, layers):
        d.text(x, 606, title, 18, color, True)
        sign = -1 if up else 1
        y = 861 if up else 666
        origin = y
        for label, thickness, width, fill in layers:
            end = y + sign * thickness * scale
            d.rect(x+53-width/2, min(y, end), width, abs(y-end), fill)
            if label:
                d.text(x+123, (y+end)/2+6, label, 16)
            y = end
        # Screw fills the central bore and protrudes a nominal 1 mm.
        tip = y + sign * scale
        d.rect(x+53-1.5*scale, min(origin, tip), 3*scale, abs(tip-origin), "#7e93a4")
        d.rect(x+53-2.75*scale, min(origin, origin-sign*3*scale), 5.5*scale, 3*scale, "#7e93a4")

    washer = ("", 0.5, 74, "#ffd179")
    nut = ("Nyloc", 4, 58, "#a4b5c2")
    chassis = ("P5   6 mm", 6, 106, "#d6e0e7")
    joint(36, "4 × M3 × 55   ↑   Tray", "#99520d", True, 4.15,
          (washer, chassis, ("Post   40 mm", 40, 38, "#ffe2af"),
           ("Ear   3 mm", 3, 106, "#ffe2af"), washer, nut))
    joint(424, "8 × M3 × 16   ↓   Feet", "#205f99", False, 12,
          (washer, ("Foot   4 mm", 4, 106, "#bfd7f0"), chassis, washer, nut))
    joint(813, "10 × M3 × 20   ↓   Deck", "#205f99", False, 10,
          (washer, ("P6   4 mm", 4, 106, "#d6e0e7"),
           ("Beam   10 mm", 10, 106, "#bfd7f0"), washer, nut))
    return d


def mounting_plan():
    d = Drawing("v2-mounting-plan", "Find the deck, bridge and camera mounting holes",
                "Top view • robot front is up, robot left is left • coordinates in millimetres", 835)
    scale = 2.45

    def xy(x, y):
        return 310 - scale*y, 404 - scale*x

    def rectangle(x, y, length, width, fill):
        d.rect(*xy(x + length/2, y + width/2), width*scale, length*scale, fill)

    rectangle(0, 0, 200, 152, "#f1f1ed")
    outline(d, base.body_parts()["existing_deck"], 62, xy, "#e0ebf2", "#a5b5c0")
    # Keep the hole grid visible beneath the three adapter plates.
    d.elements.append('<g fill-opacity="0.68">')
    outline(d, pi.plate().translate((16, 0, 76)), 77, xy, "#b7d7c2", "#4f7b63")
    rectangle(16, 0, 56, 85, "#b7d7c2")
    for spec in (rear.OPENRB, rear.IMU):
        outline(d, rear.installed_mount(spec), rear.PLATE_Z + 1, xy, "#b7d7c2", "#4f7b63")
        length, width, _ = spec.pcb_size
        rectangle(*spec.center, length, width, "#b7d7c2")
    d.elements.append('</g>')
    d.text(79, 262, "P6 row", 16, bold=True, anchor="middle")
    for row in range(1, 21):
        x = 56 - 8*row
        d.text(79, xy(x, 0)[1]+5, str(row), 14, INK if x in battery.TOP_X else MUTED, x in battery.TOP_X, "middle")
    for coords, colour in [(sensors.BRIDGE_FEET, "#a0492f"), (sensors.CAMERA_FEET, "#266992")]:
        for point in coords:
            d.circle(*xy(*point), 6, colour, colour)
    for x in battery.TOP_X:
        for side in battery.SIDES:
            d.circle(*xy(x, side * 40), 6, "white", "#414c52")
    for name, point in [("Pi 5", (15, 0)), ("RB", rear.OPENRB.center), ("IMU", rear.IMU.center)]:
        x, y = xy(*point)
        d.text(x, y+5, name, 16, bold=True, anchor="middle")
    d.text(310, 140, "FRONT  ↑", 20, bold=True, anchor="middle")
    for y, colour, title, detail in [
        (201, "#266992", "Camera base   /   P13", "Four blue holes on the lower chassis.\nRows 1 and 3 from its front, column 7 from either side.\nX = +96 / +80, Y = ±24."),
        (360, "#a0492f", "Bridge feet   /   P11 left and right", "Four rust-colored holes on the upper deck.\nRows 2 and 11 from its front, outermost columns.\nX = +40 / −32, Y = ±56."),
        (519, "#414c52", "P6 to the two side frames", "Ten white circles on P6, column 3 from each side.\nDeck rows 4, 6, 9, 13 and 16 from the front.\nX = +24 / +8 / −16 / −48 / −72, Y = ±40.\nFit M3 × 20 screws from above before the plates cover them."),
    ]:
        d.circle(583, y-6, 6, "white" if colour == "#414c52" else colour, colour)
        d.text(604, y, title, 20, colour, True)
        d.text(604, y+35, detail, 16)
    d.text(40, 755, "Count from the front edge of the named plate. The upper deck and lower chassis have different first rows.", 18)
    return d


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview-dir", type=Path)
    parser.add_argument("views", nargs="*", help="overview, boards, lidar, sled, supports, plan, placement, mount, power, camera-parts, pan-joint, tilt-cradle, tilt-connection or cradle-access (default: all)")
    args = parser.parse_args()
    views = {"overview": overview, "boards": boards, "lidar": lidar, "plan": mounting_plan,
             "sled": battery_sled, "supports": battery_supports,
             "placement": converter_placement, "mount": converter_mount, "power": servo_power,
             "camera-parts": camera_parts, "pan-joint": camera_joint,
             "tilt-cradle": tilt_cradle, "tilt-connection": tilt_connection, "cradle-access": cradle_fastener_access}
    current_views = [key for key in views if key not in ("placement", "mount")]
    for key in args.views or current_views:
        if key not in views:
            parser.error(f"unknown view: {key}")
        drawing = views[key]()
        FIGURE_PARTS[drawing.name] = ()
        drawing.save(args.preview_dir)
