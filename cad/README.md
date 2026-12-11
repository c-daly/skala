# Skala CAD

**Current v2 print selection.** Use the [v2 parts list](../docs/assembly/bom-v2.md#printed-parts) for Pi 5 centered R2, OpenRB/BNO085, paired forward20 LiDAR parts, the [rear-exit P13](out/stl/camera_pan_base_rear_exit_s1.stl), the top-loading yoke and the [LM2596 trial mount](out/stl/lm2596_mount_43x21_trial.stl) with two [4 mm spacers](out/stl/lm2596_mount_spacer_4mm.stl). Regenerate P13 with `uv run --frozen cad/camera_pan_base_rear_exit.py` and the buck mount with `uv run --frozen cad/lm2596_chassis_mount.py`. The P9/P10 and earlier sensor exports in the catalogs below document previous fits.

The passive camera-pivot fit trial is [camera_pivot_bush_4p5_trial.py](camera_pivot_bush_4p5_trial.py), exporting a 4.5 mm sleeve to `out/stl/` and `out/step/`. The original 4 mm P16 bound on an assembled print under the tightened nyloc; the longer sleeve and adjusted outside washer stack require a physical fit check before use.

The active candidate is **P0-S1-2026-11-02-R2**: two reusable track modules on removable fixed brackets. The [assembly guide](../docs/assembly/assembly-v2.md) owns the build sequence; the [build review](../docs/assembly/p0-build-review.md) owns unresolved conditions. Geometry checks are not a print release.

Use the [purchasing BOM](../docs/assembly/bom-v2.md) for supplier links, pack sizes and combined hardware quantities for the lower and deck/board assemblies. The historical **P0-U1-2026-11-03** export added P9/P10 while retaining the printed chassis and deck.

The [complete-system design](../docs/assembly/hardware-v2.md) extends requirements through power, sensors, wiring and commissioning. **P0-U2-2026-11-06** adds eight conditional sensor fit files (P11L/R–P17) while retaining the chassis, deck and board adapters. The electrical enclosure and battery restraints still lack released CAD. U2 adapter columns are not the WM8960 pillars; the sensor candidate specifies a separate M2.5 stack.

## Sources

**SH1 first shell CAD, 2026-11-26:** [cut-back cheeks, side covers and independent deck brackets](../docs/design/shell-first-fit.md) are exported separately under `review/shell/`. Run `.venv/bin/python cad/build_shell_s1.py`, then `.venv/bin/python cad/preview_shell_s1.py`. The package contains the first left-side fit set; the installed STEP shows both sides. The builder checks retained-assembly clearance, the rigid head bound, sampled optical/removal paths and exported meshes. These are first-fit pieces; the remaining enclosure and physical qualification are outstanding. Existing `out/` files are preserved.

| File | Responsibility |
| --- | --- |
| build.py | Normal build entry point; current STEP/STL outputs under out/ |
| print_parts.json | Printed-part IDs, names, exact STL filenames and visual identification; shared with drawing legends and vault export |
| staged_base.json | Configured dimensions, component counts, reuse policy and release conditions |
| staged_base.py | Track-module body, fixed brackets, installed hardware and lower assembly |
| check_staged_base.py | Geometry, interfaces, connector access, bolt stacks and bed fit |
| harness_s1.py | R12 lower drive-lead route, restraints and their hardware |
| upper_s1.py | U1 deck columns, OpenCR/Pi 4B adapters, PCB supports and installed geometry |
| audit_upper_s1.py | U1 hole, fastener, component-clearance and assembly-order checks, including negative cases |
| export_s0_fit.py | Implementation used by build.py; oriented fit parts and exported-mesh validation |
| release_p0.json | Active revision and pointer to release requirements |
| actuator_options.json | Later S2 pitch-actuator comparison, not an S1 purchase list |
| sensors_s1.py / sensor_parts.json | U2 sensor geometry, IDs, filenames and individual matching conditions |
| audit_sensors_s1.py | Sensor holes, fastener stacks, component clearances, camera sweep and manufacturer-model checks |
| export_sensors_s1.py | Conditional sensor STEP/STL output, called by the normal build after lower/U1 export |
| shell_s1.py | SH1 side covers, cut-back cheeks and separate deck brackets |
| build_shell_s1.py | Shell geometry audit, first-fit STEP/STL exports, installed STEP and package |
| preview_shell_s1.py | Front, side and maintenance views rendered from actual shell and retained assembly CAD |

S1 derives its corrected motor pocket and idler geometry from review/r1/step/arm_p0_r1.step, then replaces the root interface and adds mounting pads and cable openings. The existing tip hub and vendor ICT-01 link are also geometry-pinned. Reference hashes cover STEP DATA sections; changing an export timestamp does not change geometry. The review receipt separately records exact source-file hashes.

The installed check imports the existing chassis and deck STEP files. The older params.py, parts/arm_p0.py and R1 scripts are not S1's source of dimensions. They contain incompatible assumptions and must not regenerate its carrier. The normal build now uses staged_base.py through export_s0_fit.py.

## Run and inspect

    uv sync
    uv run cad/build.py

The normal build exports nine lower/U1 fit STLs plus eight conditional U2 sensor STLs in the project's established output folders. P3 uses its reviewed native STEP. The lower/U1 files are:

| Part | STL | STEP |
| --- | --- | --- |
| Motor fit coupon | out/stl/motor_fit_coupon_s1.stl | out/step/motor_fit_coupon_s1.step |
| Bearing fit coupon | out/stl/bearing_fit_coupon_s1.stl | out/step/bearing_fit_coupon_s1.step |
| Track carrier | out/stl/track_carrier_s1.stl | out/step/track_carrier_s1.step |
| Fixed bracket | out/stl/fixed_bracket_s1.stl | out/step/fixed_bracket_s1.step |
| Tip hub with cap pilots, 19.3 mm bore | out/stl/tip_hub_p0.stl | out/step/tip_hub_p0.step |
| Idler bearing cap | out/stl/idler_bearing_cap_s1.stl | out/step/idler_bearing_cap_s1.step |
| Drive-lead restraint | out/stl/drive_lead_restraint_s1.stl | out/step/drive_lead_restraint_s1.step |
| OpenCR adapter, P9 | out/stl/opencr_adapter_s1.stl | out/step/opencr_adapter_s1.step |
| Pi 4B adapter, P10 | out/stl/pi4_adapter_s1.stl | out/step/pi4_adapter_s1.step |

The build prints their full paths and validates the exported mesh bytes. `out/FIT_ARTICLES.json` records the revision, results and source hashes. The 2026-10-31 carrier and motor coupon restore a continuous 28 × 10 mm backplate beneath the motor; older open-bottom carrier files are superseded. The normal build rejects a missing or thinned backplate before writing print files. Print the 70 × 55.3 mm motor coupon first, then one module after the coupon passes. The carrier is already rotated 45°, with a 183.35 mm square footprint; its 5 mm brim fits the 220 mm bed. The assembly guide specifies supports and acceptance checks. These are fit articles, with no qualified payload rating.

After changing lower geometry or hardware, run the assembly checks and regenerate review views:

    uv run cad/check_staged_base.py
    uv run cad/staged_base.py --export-review
    uv run cad/audit_s1_assembly.py --output cad/validation/p0-s1-assembly-audit-2026-11-02.json

The assembly audit separately checks insertion paths, tool envelopes, idler washer seating and the full lower lead bend/restraint. It does not establish printed fits, cable fatigue or structural performance.

For the deck/board stage, run:

    uv run cad/audit_upper_s1.py --output cad/validation/p0-u1-2026-11-03.json --export-step cad/review/upper/upper_deck_s1.step
    uv run docs/assembly/figures/make_upper_figures.py --preview-dir /tmp/skala-upper-figures

The U1 audit checks the retained plate holes, column/bolt stacks, PCB spacers and actual OpenCR CAD. The Pi is an outline/mounting envelope from its manufacturer drawing, not a full component model. HAT/cooling, sensors, wiring and structural qualification are outside this receipt. The installed review STEP uses robot coordinates; exported printing STEP/STL files are translated onto the bed.

For U2 sensor changes, run these in order:

    uv run cad/audit_sensors_s1.py
    uv run cad/build.py
    uv run docs/assembly/figures/make_sensor_figures.py --preview-dir /tmp/skala-sensor-figures
    uv run docs/assembly/figures/make_camera_assembly_figures.py --preview-dir /tmp/skala-camera-assembly
    uv run docs/assembly/figures/make_lidar_assembly_figures.py --preview-dir /tmp/skala-lidar-assembly

For the v2 camera illustrations, run `uv run docs/assembly/figures/make_workshop_v2_figures.py --preview-dir /tmp/skala-v2-figures camera-parts pan-joint placement overview`. The earlier U2 figures and their source hashes remain in `docs/assembly/figures/u2-camera-assembly-sources.json`.

For LiDAR assembly wording or illustration changes alone, run `make_lidar_assembly_figures.py` and inspect both PNG previews. It renders the existing P11L/P11R/P12/P17 geometry and explains the still-unfinished PCB attachment without inventing its supports. `docs/assembly/figures/lidar_display.py` supplies a recognizable A1 based on the retained SLAMTEC drawing: teardrop base, belt/pulley, optical head and motor. This is illustration geometry, not manufacturer CAD or a replacement for the clearance envelopes in `sensors_s1.py`. The source/output hashes are recorded in `docs/assembly/figures/u2-lidar-assembly-sources.json`. Neither illustration-only workflow changes the printable geometry or establishes physical fit.

Changes to `lidar_display.py` also require regenerating `make_completed_sensor_view.py --preview-dir /tmp/skala-completed-assembly` and inspecting the whole-robot preview. After edits to that shared renderer, regenerate the camera figures as well so their renderer hash stays current. SLAMTEC's linked A1 CAD downloads returned access/certificate errors on 2026-11-25; no downloaded manufacturer model is claimed for this display helper.

`out/SENSOR_FIT_ARTICLES.json` records validated sensor meshes and source hashes. `review/upper/sensor_stack_s1.step` shows installed coordinates and explicitly named hardware envelopes. The source registry `vendor/sensor_sources.json` distinguishes the actual Camera 3/HAT models from the conditional MG90S and A1 envelopes. The current A1/interface identity, HAT seating, servo/horn match and moving ribbon still need the guide's checks. The normal build refuses to export against a stale or failed sensor audit; it does not rerun that expensive audit silently.

The dev dependencies include manifold3d for mesh comparisons. The exporter checks geometry before writing:

| Output under review/staged-base/ | Use |
| --- | --- |
| track_carrier_s1.step | Revised printed arm/track-module body |
| fixed_bracket_s1.step | Temporary chassis attachment, two per module |
| fixed_base_s1.step | Lower assembly including hardware envelopes |
| module.svg, base_top.svg | Module and installed lower-base views |
| REVIEW_STATUS.json | Results, limitations and source hashes |

## Top-loading P14 for the side-exit MG90S

Print one [P14 yoke](out/stl/camera_yoke_top_load_s1.stl) and one [removable crossbar](out/stl/camera_yoke_top_load_bar_s1.stl) at 100% scale in the supplied orientations. The yoke sits on its floor and the bar sits on its broad outside face. Use the project's 0.20 mm layer and six-wall first-fit profile. For v2, pair this yoke with the rear-exit P13. Reuse P15, P16 and the servo hardware. The crossbar takes **two additional M2×10 screws, four small M2 washers (0.5 mm thick) and two M2 plain nuts**. The [yoke STEP](out/step/camera_yoke_top_load_s1.step) and [crossbar STEP](out/step/camera_yoke_top_load_bar_s1.step) are also available.

![Outside face of the P14 motor wall and matching crossbar with their upper screw holes circled](out/svg/camera_yoke_top_load_fastening.svg)

1. With power off and the cradle out, attach P14 to the pan horn following [step 10.2](../docs/assembly/assembly-v2.md#102-join-the-swivel-to-the-pan-servo). Leave the crossbar off. The two outside hex pockets stop the servo-flange nuts turning but do not retain them. Seat each nut using an M2×10 screw through the empty wall as a handle, secure an outside edge with a tiny spot of five-minute epoxy clear of the threads, let it cure, and remove the screws before lowering the servo. Keep the channel clear. [Full nut-setting sequence](../docs/assembly/assembly-v2.md#103-fit-the-tilt-mechanism-and-camera)
2. Hold the MG90S above the open channel with its mounting tabs just inside the wall and the lead hanging outside. The shaft points toward the opposite upright. Sight across to its pivot hole to choose the correct orientation of the offset shaft. Lower the servo vertically between the posts. Both tabs should lie flat and their holes should line up with the lower pair of holes. Reuse the two M2×10 screws with a washer under each head through the tabs and wall into the held nuts. If either tab sits proud or the lead is pinched, lift the servo out before tightening.
3. From outside, place the bar across the tops of the posts with the raised tongue in the gap. The two round holes are 4 mm below the post tops and 31 mm apart, centre to centre. From inside the U, pass an M2×10 screw and washer horizontally through each post and the bar, then fit a washer and plain nut outside. Snug both. Check that the lead clears the bar and screws.
4. Fit the P15 horn, pivot bush and camera using [the cradle and pivot steps](../docs/assembly/assembly-v2.md#103-fit-the-tilt-mechanism-and-camera). Check horn retention, free pivot movement and cable slack on the assembled head before powering it.

Regenerate just this pair with `uv run --frozen cad/camera_yoke_top_load.py`. The normal CAD build also exports them. The channel is 24.0 mm wide for the nominal 22.8 mm case. The generator checks a continuous vertical insertion envelope, seated crossbar clearance, crossbar screw passages, P15 clearance at one-degree intervals from −45° to +30°, and each exported mesh. The lead check assumes it stays outside the wall. Fit of the owned servo, print tolerances and crossbar strength still need a physical check.

## Existing files and evidence

The printed IDs and filenames are fixed by `print_parts.json`: P1 Track carrier `track_carrier_s1.stl`, P2 Fixed bracket `fixed_bracket_s1.stl`, P3 Tip hub `tip_hub_p0.stl`, P4 Hub spacer `hub_spacer_p0.stl`, P5 Chassis `chassis_p0.stl`, P6 Upper deck `deck_p0.stl`, P7 Drive-lead restraint `drive_lead_restraint_s1.stl`, P8 Idler bearing cap `idler_bearing_cap_s1.stl`, P9 OpenCR adapter `opencr_adapter_s1.stl`, and P10 Pi 4B adapter `pi4_adapter_s1.stl`. F1/F2 are test pieces. The guide and BOM link all twelve files, including retained files, inside the vault. Vault preparation rejects a missing ID/name/filename mapping in either document.

**Axial-retention correction, 2026-11-02:** reprint P3 with its reinforced rear collar and three cap pilots; add P8 and three H8 M2×6 DIN 965 countersunk screws. The 19.3 mm bearing bore remains a fit candidate. P8 mechanically captures the rear outer ring with 0.2 mm nominal play and 1 mm carrier clearance. The axle, bearings, spacers and wheel plane are unchanged. The normal build exports P3 from its pinned native STEP; source changes require a reviewed STEP regeneration and updated pin. Fit, free rotation and physical retention remain to be checked on one complete stack.

The chassis, deck and tip-hub reference geometries used by S1 remain under out/step/. The normal build preserves those STEP references, exports the current hub STL, and leaves existing spacer/chassis/deck STLs intact. It does not regenerate superseded arms or pitch mounts. Legacy regeneration requires `uv run cad/build.py --legacy`, optionally followed by a legacy part name; it must not overwrite a pinned reference without renewed review.

The validation directory contains engineering receipts. The [build review](../docs/assembly/p0-build-review.md) identifies what they support. Display sprockets are simplified envelopes; links use the retained vendor STEP. Real engagement and loaded tension need physical qualification.

## Refresh the vault reading copies

Obsidian is the main reading location. The exporter places full guides, readable register tables and the current labelled assembly illustrations inside the vault, preserving the existing guide/spec note names. It converts reading links to vault-local wikilinks and checks their targets and heading text. Source prose remains in this repository; project narrative and shared Talos context remain in the vault.

After a geometry or illustration change, generate and visually inspect the assembly figures first:

    uv run docs/assembly/figures/make_s1_figures.py --preview-dir /tmp/skala-s1-assembly-figures

From the repository root, prepare a bundle for both the WSL source vault and the Windows viewing vault. Replace the example paths with the actual vault locations:

    python scripts/sync_vault_docs.py --stage /tmp/skala-vault-reading --vault /path/to/source-vault --vault /path/to/viewing-vault

Inspect the files under `/tmp/skala-vault-reading/files/`, then apply that exact bundle:

    python scripts/sync_vault_docs.py --stage /tmp/skala-vault-reading --apply

Preparation does not change either vault. Application refuses changed source files or conflicting edits since preparation, writes only the named notes/assets, and verifies both copies. It does not commit or push vault changes. Start reading at `10-projects/skala/Skala` in Obsidian. Path and heading validation does not substitute for checking rendering in the app.
