"""Create the portable canopy workshop archive from checked exports."""

from pathlib import Path
from hashlib import sha256
import json
import re
from zipfile import ZipFile, ZIP_DEFLATED
from build123d import import_step

cad = Path(__file__).resolve().parent
out = cad / "review/canopy"
docs = cad.parent / "docs/assembly"
receipt = json.loads((out / "checks.json").read_text())
model = import_step(str(out / "installed.step"))
assert len(model.solids()) == len(receipt["installed_prints"]) == 11
assert all(s.is_valid for s in model.solids())
assert len(receipt["stl_sha256"]) == 10 and not receipt["intersections"]
assert receipt["bridge_fasteners"]["rear_P12_head_height_mm"] == 0.8
archive = out / "skala-canopy-fit.zip"
with ZipFile(archive, "w", ZIP_DEFLATED) as z:
    for filename, digest in receipt["stl_sha256"].items():
        part = out / "stl" / filename
        assert sha256(part.read_bytes()).hexdigest() == digest
        z.write(part, "stl/" + filename)
        step = out / "step" / part.with_suffix(".step").name
        z.write(step, "step/" + step.name)
    for file in ("parts.json", "checks.json", "installed.step"):
        z.write(out / file, file)
    for file in sorted(out.glob("lengthwise-canopy-*.png")):
        z.write(file, file.name)
    guide = (docs / "canopy-fit.md").read_text().replace("../../cad/review/canopy/", "")
    guide = guide.replace(
        "[Download STLs, STEP files, views and checks](skala-canopy-fit.zip) · ", ""
    )
    z.writestr("README.md", guide)
    z.write(docs / "Skala-P6-Bridge-Fit.pdf", "Skala-P6-Bridge-Fit.pdf")
    battery = (
        (docs / "lengthwise-batteries.md")
        .read_text()
        .replace("(canopy-fit.md)", "(README.md)")
    )
    # The full v2 manuals live in the checkout. Keep the portable guide's
    # local links limited to files actually distributed with the canopy.
    battery = re.sub(
        r"\[([^]]+)\]\(((?:assembly|bom)-v2\.md)#[^)]+\)",
        r"\1 (Skala checkout, docs/assembly/\2)", battery,
    )
    battery = re.sub(
        r"\[([^]]+)\]\(\.\./\.\./cad/([^)]+)\)", r"\1 (Skala checkout, cad/\2)", battery
    )
    z.writestr("lengthwise-batteries.md", battery)
    for file in sorted(set(re.findall(r"\]\((figures/[\w.-]+)\)", battery))):
        z.write(docs / file, file)
    for name in (
        "print_lengthwise_shell",
        "check_lengthwise_shell",
        "check_bridge_fit",
        "render_canopy_fit",
        "package_canopy",
    ):
        z.write(cad / (name + ".py"), "cad/" + name + ".py")
with ZipFile(archive) as z:
    assert z.testzip() is None
    print(archive, len(z.namelist()), "entries verified")
