"""Build the two-piece, top-loading P14 fit candidate in millimetres."""
from pathlib import Path

from build123d import Axis, export_step, export_stl

from export_s0_fit import validate_stl
import sensors_s1 as camera


OUT = Path(__file__).resolve().parent / "out"
# Local P14 coordinates. The flange seats against Y=28. The lead stays outboard.
WALL_Y = 30.0
BODY_X = 5.5
SLOT_WIDTH = 24.0
SLOT_BOTTOM = camera.TILT_Z - 6.8
WALL_TOP = 87.0
BAR_BOTTOM = camera.TILT_Z + 7.0
BAR_HEIGHT = WALL_TOP - BAR_BOTTOM
BAR_CENTRE_Z = (WALL_TOP + BAR_BOTTOM) / 2
BAR_SCREW_X = (-10.0, 21.0)


def parts():
    yoke = camera.pan_yoke()
    channel_height = WALL_TOP + 1 - SLOT_BOTTOM
    yoke -= camera.box((SLOT_WIDTH, 6, channel_height),
                       (BODY_X, WALL_Y, SLOT_BOTTOM + channel_height / 2))

    # A flush tongue locates the bar between the posts, with 0.3 mm per side.
    # The outer strap laps both posts and accepts accessible through-fasteners.
    bar = camera.box((38, 3, BAR_HEIGHT), (BODY_X, 33.5, BAR_CENTRE_Z))
    bar += camera.box((SLOT_WIDTH - 0.6, 4, BAR_HEIGHT),
                      (BODY_X, WALL_Y, BAR_CENTRE_Z))
    for x in BAR_SCREW_X:
        through_hole = camera.cyl(1.2, 12, (x, 25, BAR_CENTRE_Z), "y")
        yoke -= through_hole
        bar -= through_hole
    return yoke, bar


def check_clear(first, second, interface):
    overlap = (first & second).volume
    if overlap > 0.001:
        raise ValueError(f"{interface}: {overlap:.4f} mm³ interference")


def check_fit(yoke, bar):
    servo = camera.tilt_servo()
    check_clear(yoke, bar, "crossbar seated on posts")
    check_clear(servo, bar, "installed servo and crossbar")
    # Extend each nominal servo feature's bounding box up to the approach
    # plane. This tests the entire vertical path, including flange and spline.
    # The wide outboard strip reserves an exit to either side for a flat lead.
    sweep_top = WALL_TOP + 25
    for name, x_min, x_max, y_min, y_max, bottom in (
        ("body", -5.9, 16.9, 22, 44.5, camera.TILT_Z - 6.2),
        ("flanges", -10.75, 21.75, 25.5, 28, camera.TILT_Z - 6.2),
        ("spline", -3, 3, 16, 22, camera.TILT_Z - 3),
        ("outboard lead", -30, 40, 36, 46, camera.TILT_Z - 6.2),
    ):
        swept = camera.box((x_max - x_min, y_max - y_min, sweep_top - bottom),
                           ((x_min + x_max) / 2, (y_min + y_max) / 2,
                            (sweep_top + bottom) / 2))
        check_clear(yoke, swept, f"{name} vertical insertion")
        for nut in camera.tilt_mount_nuts():
            check_clear(nut, swept, f"{name} insertion past preloaded nut")
    for x in BAR_SCREW_X:
        shank = camera.cyl(1, 10, (x, 27.5, BAR_CENTRE_Z), "y")
        check_clear(yoke, shank, "crossbar screw through post")
        check_clear(bar, shank, "crossbar screw through bar")
    cradle = camera.camera_cradle()
    # Include the entire installed passive-pivot screw, not just the head.
    # The former 16 mm shank reaches a camera support post at zero tilt.
    pivot_shank = camera.cyl(1.5, 14, (0, -28.5, camera.TILT_Z), "y")
    # Existing 16 mm screw with three extra 0.5 mm washers outside the wall:
    # the under-head plane moves 1.5 mm outward without squeezing P15.
    shimmed_pivot_shank = camera.cyl(1.5, 16, (0, -30, camera.TILT_Z), "y")
    # Longer 4.5 mm trial sleeve uses two extra 0.5 mm outer washers instead.
    trial_shank = camera.cyl(1.5, 16, (0, -29.5, camera.TILT_Z), "y")
    trial_inner_washer = camera.cyl(3.5, .5, (0, -19.5, camera.TILT_Z), "y")
    trial_nut = camera.cyl(3.15, 4, (0, -19, camera.TILT_Z), "y")
    for angle in range(-45, 31):
        check_clear(camera.tilt(cradle, angle), bar, f"P15 at {angle} degrees")
        check_clear(camera.tilt(cradle, angle), pivot_shank,
                    f"M3×14 pivot and P15 at {angle} degrees")
        check_clear(camera.tilt(cradle, angle), shimmed_pivot_shank,
                    f"shimmed M3×16 pivot and P15 at {angle} degrees")
        for name, fixed_part in (("shaft", trial_shank), ("inner washer", trial_inner_washer),
                                 ("nyloc", trial_nut)):
            check_clear(camera.tilt(cradle, angle), fixed_part,
                        f"4.5 mm trial sleeve {name} and P15 at {angle} degrees")


def main():
    yoke, bar = parts()
    check_fit(yoke, bar)
    for name, part in (("camera_yoke_top_load_s1", yoke),
                       ("camera_yoke_top_load_bar_s1", bar.rotate(Axis.X, -90))):
        if not part.is_valid or len(part.solids()) != 1:
            raise ValueError(f"{name}: invalid CAD solid")
        origin = part.bounding_box().min
        part = part.translate((-origin.X, -origin.Y, -origin.Z))
        part.label = name
        for extension in ("step", "stl"):
            (OUT / extension).mkdir(parents=True, exist_ok=True)
        export_step(part, str(OUT / "step" / f"{name}.step"))
        mesh = OUT / "stl" / f"{name}.stl"
        export_stl(part, str(mesh), tolerance=0.025, angular_tolerance=0.1)
        print(name, validate_stl(mesh, part.volume), flush=True)


if __name__ == "__main__":
    main()
