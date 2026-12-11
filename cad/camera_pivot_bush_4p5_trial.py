"""Export a longer passive camera-pivot sleeve for a physical clamp-fit trial.

P15's nominal ear is 3 mm thick. The original 4 mm P16 leaves only 0.5 mm
clearance at each face, which has bound on an assembled print when clamped.
This 4.5 mm candidate leaves 1.5 mm total axial clearance if parts match
nominal dimensions. The ear can slide on the sleeve, so this does not
guarantee a gap at both faces. It must still
be measured and tested on the actual print; CAD cannot prove free rotation.
"""
from pathlib import Path

from build123d import Align, Cylinder, export_step, export_stl

from export_s0_fit import validate_stl


OUT = Path(__file__).resolve().parent / "out"
NAME = "camera_pivot_bush_4p5_trial"


def part():
    sleeve = Cylinder(2.5, 4.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    bore = Cylinder(1.6, 6, align=(Align.CENTER, Align.CENTER, Align.MIN)).translate((0, 0, -0.5))
    return sleeve - bore


def main():
    sleeve = part()
    if not sleeve.is_valid or len(sleeve.solids()) != 1:
        raise ValueError("Pivot sleeve is not one valid solid")
    if abs(sleeve.bounding_box().size.Z - 4.5) > 1e-6:
        raise ValueError("Pivot sleeve length is wrong")
    for extension in ("stl", "step"):
        (OUT / extension).mkdir(parents=True, exist_ok=True)
    export_step(sleeve, str(OUT / "step" / f"{NAME}.step"))
    mesh = OUT / "stl" / f"{NAME}.stl"
    export_stl(sleeve, str(mesh), tolerance=0.025, angular_tolerance=0.1)
    print(NAME, validate_stl(mesh, sleeve.volume))


if __name__ == "__main__":
    main()
