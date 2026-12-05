# Centering-only CAD check — 2026-12-02

Requested scope: keep the original P10 rectangular plate and lower mounting
holes; move only the Pi mounting pattern so the PCB is centered.

**Result: this isolated change fails. Do not print these review files.**

- Original plate: 64 × 96 × 3 mm, unchanged.
- Pi PCB envelope: 56 × 85 mm, now centered in both axes.
- Pi mounting pattern: 49 × 58 mm, shifted 10 mm away from the USB side.
- Lower mounting pattern: 48 × 80 mm, unchanged.
- All four lower mounting holes now lie beneath the PCB. Their centres are
  2.5 mm inside its short ends and 4 mm inside its long edges.
- Two moved Pi holes are only 1.118 mm from lower fixing holes. Their bore
  radii sum to 3.05 mm, so those holes merge rather than retaining separate
  fastener seats. Increasing the PCB standoff height does not separate them.

`review.json` records the actual modeled interference results.
`centering-comparison.png` renders the original and revised exported meshes,
with PCB outlines and hole markers. `centered-review-only.step` contains the
plate and PCB envelope at assembly height; the STL is retained for review,
not fabrication. No alternative attachment scheme is selected by this check.

Reproduce from repository root:

```sh
.venv/bin/python cad/center_pi_on_original.py
.venv/bin/python cad/preview_pi_centering.py
```
