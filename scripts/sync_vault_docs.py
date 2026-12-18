#!/usr/bin/env python3
"""Prepare and validate Skala's Obsidian reading copy, then apply that bundle.

Source prose and CAD registers remain in this repository. Vault-specific context
stays in the vault. Only named files are touched; concurrent edits abort apply.
This is a one-way export: reconcile newer vault decisions and prose into the
repository before preparing a bundle. It does not import vault changes.
"""

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


REPO = Path(__file__).resolve().parents[1]
PROJECT = "10-projects/skala/"
GUIDE = PROJECT + "2026-10-26-p0-assembly-guide.md"
BOM = PROJECT + "bill-of-materials.md"
SPEC = PROJECT + "2026-10-24-physical-design-spec.md"
REVIEW = PROJECT + "build-review.md"
CAD = PROJECT + "cad-workflow.md"
PARTS = PROJECT + "parts-and-interfaces.md"
PITCH = PROJECT + "pitch-actuator-comparison.md"
AUDIO = PROJECT + "audio-memory-handoff.md"
SYSTEM = PROJECT + "s1-system-design.md"
HOME = PROJECT + "Skala.md"
NARRATIVE = PROJECT + "narrative.md"
TALOS = "10-projects/LOGOS/talos/2026-10-24-capability-manifest-design.md"
MODULE = PROJECT + "attachments/s1-track-module.svg"
BASE = PROJECT + "attachments/s1-fixed-base.svg"
FIGURES = {
    **{f"docs/assembly/figures/{name}.png": PROJECT + f"attachments/{name}.png"
       for name in ("lengthwise-batteries", "lengthwise-mounts")},
    "docs/assembly/figures/two-battery-deck-fit.svg": PROJECT + "attachments/two-battery-deck-fit.svg",
    **{f"docs/assembly/figures/{name}.svg": PROJECT + f"attachments/{name}.svg"
       for name in ("v2-complete", "v2-deck-boards", "v2-lidar-exploded", "v2-servo-power",
                    "v2-mounting-plan", "v2-battery-sled", "v2-battery-supports", "v2-bridge-feet",
                    "v2-camera-parts", "v2-camera-pan-assembly", "v2-tilt-cradle-assembly",
                    "v2-tilt-cradle-connection", "v2-p15-horn-access")},
    "docs/concept/exterior-shell-panel-plan.svg": PROJECT + "attachments/exterior-shell-panel-plan.svg",
    "docs/assembly/figures/s1-00-idler-parts.svg": PROJECT + "attachments/s1-00-idler-parts.svg",
    "docs/assembly/figures/s1-01-overview.svg": BASE,
    "docs/assembly/figures/s1-02-motor.svg": MODULE,
    **{f"docs/assembly/figures/{name}.svg": PROJECT + f"attachments/{name}.svg"
       for name in ("s1-02-cable-route", "s1-03-idler", "s1-04-brackets", "s1-05-track", "s1-06-chassis", "s1-07-connections", "s1-08-lead-restraint")},
    **{f"docs/assembly/figures/{name}.svg": PROJECT + f"attachments/{name}.svg"
       for name in ("u1-01-deck-holes", "u1-02-board-layout", "u1-03-fastener-stacks")},
    **{f"docs/assembly/figures/{name}.svg": PROJECT + f"attachments/{name}.svg"
       for name in ("u2-01-sensor-layout", "u2-02-camera-pivot", "u2-03-sensor-stacks", "u2-04-completed-assembly",
                    "u2-05-camera-pan-assembly", "u2-06-camera-part-identification",
                    "u2-07-lidar-assembly", "u2-08-lidar-board-carrier")},
}
PRINT_PARTS = json.loads((REPO / "cad/print_parts.json").read_text())
SENSOR_PARTS = json.loads((REPO / "cad/sensor_parts.json").read_text())
SENSOR_FILES = {"cad/out/stl/" + p["stl"]: PROJECT + "attachments/" + p["stl"] for p in SENSOR_PARTS}
SUPPORT_FILES = {
    "docs/assembly/Skala-Battery-Bay-20261214.pdf": PROJECT + "attachments/Skala-Battery-Bay-20261214.pdf",
    "docs/assembly/Skala-P6-Bridge-Fit.pdf": PROJECT + "attachments/Skala-P6-Bridge-Fit.pdf",
    **{f"cad/review/canopy/{name}": PROJECT + f"attachments/{name}"
       for name in ("skala-canopy-fit.zip", "lengthwise-canopy-front-quarter.png",
                    "lengthwise-canopy-rear-left.png", "stl/insert_trial.stl")},
    "cad/lengthwise_batteries.py": PROJECT + "attachments/lengthwise_batteries.py",
    "cad/review/lengthwise-batteries/layout.step": PROJECT + "attachments/lengthwise-layout.step",
    **{f"cad/review/lengthwise-batteries/{ext}/{name}.{ext}": PROJECT + f"attachments/{name}.{ext}"
       for ext in ("stl", "step") for name in (
           "deck_frame_left", "deck_frame_right", "drive_tray",
           "tray_post_40mm", "talentcell_sled")},
    "cad/two_battery_deck.py": PROJECT + "attachments/two_battery_deck.py",
    **{f"cad/out/{ext}/{name}.{ext}": PROJECT + f"attachments/{name}.{ext}"
       for ext in ("stl", "step") for name in (
           "deck_side_support_L", "deck_side_support_R", "drive_battery_subdeck",
           "subdeck_spacer", "talentcell_rail_L", "talentcell_rail_R",
           "talentcell_center_rail")},
    **{f"cad/out/{ext}/{part}.{ext}": PROJECT + f"attachments/{part}.{ext}" for part in
       ("pca9685_mount_trial", "pca9685_mount_spacer_4mm") for ext in ("stl", "step")},
    "cad/camera_pivot_bush_4p5_trial.py": PROJECT + "attachments/camera_pivot_bush_4p5_trial.py",
    "cad/review/pi5-r2/pi5_adapter_centered_r2.stl": PROJECT + "attachments/pi5_adapter_centered_r2.stl",
    "cad/review/pi5-r2/assembly-preview.png": PROJECT + "attachments/pi5-r2-assembly-preview.png",
    "cad/review/lidar-carrier-forward20/preview.png": PROJECT + "attachments/lidar-forward20-preview.png",
    **{f"cad/review/lidar-carrier-forward20/{name}": PROJECT + f"attachments/{name}" for name in
       ("lidar_bridge_forward20.stl", "lidar_interface_carrier_forward20.stl")},
    **{f"cad/out/{ext}/{part}.{ext}": PROJECT + f"attachments/{part}.{ext}" for part in
       ("camera_yoke_top_load_s1", "camera_yoke_top_load_bar_s1", "camera_pan_base_rear_exit_s1",
        "lm2596_mount_43x21_trial", "lm2596_mount_spacer_4mm", "camera_pivot_bush_4p5_trial") for ext in ("stl", "step")},
    "cad/out/stl/P15-cradle-integral-horn-seat.stl": PROJECT + "attachments/P15-cradle-integral-horn-seat.stl",
    "cad/out/stl/P14-pan-yoke-integral-horn-seat.stl": PROJECT + "attachments/P14-pan-yoke-integral-horn-seat.stl",
    "cad/out/stl/camera_yoke_retainer_s1.stl": PROJECT + "attachments/camera_yoke_retainer_s1.stl",
    "docs/assembly/figures/P15-integral-seat-assembly.png": PROJECT + "attachments/P15-integral-seat-assembly.png",
    "docs/assembly/figures/P14-integral-seat-assembly.png": PROJECT + "attachments/P14-integral-seat-assembly.png",
    "cad/out/stl/P15-tilt-horn-clamp-31p5.stl": PROJECT + "attachments/P15-tilt-horn-clamp-31p5.stl",
    "docs/assembly/figures/P15-tilt-horn-clamp-assembly.png": PROJECT + "attachments/P15-tilt-horn-clamp-assembly.png",
    "cad/out/stl/camera_cradle_horn_clearance_s1.stl": PROJECT + "attachments/camera_cradle_horn_clearance_s1.stl",
    "cad/out/stl/camera_yoke_complete_plate_s1.stl": PROJECT + "attachments/camera_yoke_complete_plate_s1.stl",
    "cad/out/svg/camera_yoke_top_load_fastening.svg": PROJECT + "attachments/camera_yoke_top_load_fastening.svg",
    **{f"cad/review/openrb-bno085/{name}": PROJECT + f"attachments/{name}"
       for name in ("openrb150_mount.stl", "bno085_mount.stl")},
    "cad/review/openrb-bno085/placement.png": PROJECT + "attachments/openrb-bno085-placement.png",
    "cad/review/openrb-bno085/validation.json": PROJECT + "attachments/openrb-bno085-validation.json",
    "config/robot/ros-env.bash": PROJECT + "attachments/robot-ros-env.bash",
    "config/robot/foxglove.yaml": PROJECT + "attachments/robot-foxglove.yaml",
    "config/robot/skala-foxglove.service": PROJECT + "attachments/skala-foxglove.service",
    "config/robot/validation-2026-11-27.json": PROJECT + "attachments/robot-connection-validation-2026-11-27.json",
    "config/robot/validation-2026-11-28.json": PROJECT + "attachments/robot-connection-validation-2026-11-28.json",
    "config/robot/foxglove-skala-robot.json": PROJECT + "attachments/foxglove-skala-robot.json",
    "scripts/skala-robot-bridge": PROJECT + "attachments/skala-robot-bridge",
    "scripts/setup-robot-ssh.ps1": PROJECT + "attachments/setup-robot-ssh.ps1",
    "software/skala_sim/web/floorplan.svg": PROJECT + "attachments/skala-floorplan.svg",
    **{f"software/skala_sim/validation/2026-11-27/floorplan/{name}": PROJECT + f"attachments/skala-floorplan-2026-11-27-{name}" for name in (
        "validation.json", "rviz-interactive.json", "rviz-window.png", "foxglove-transport.json",
        "foxglove-dashboard.json", "recording.json", "foxglove-dashboard.png",
        "foxglove-diagnostics.png", "foxglove-recording.png")},
    "software/skala_sim/config/foxglove-skala.json": PROJECT + "attachments/foxglove-skala.json",
    **{f"software/skala_sim/validation/2026-11-27/{name}": PROJECT + f"attachments/skala-sim-2026-11-27-{name}" for name in (
        "qualification.json", "validation.json", "demo.json", "controls-validation.json",
        "controls.png", "gazebo-window.png", "rviz-window.png")},
    "docker/ros2/validation-2026-11-27.json": PROJECT + "attachments/ros2-workstation-validation-2026-11-27.json",
    "docs/concept/2026-11-26-shell-cad.png": PROJECT + "attachments/2026-11-26-shell-cad.png",
    "docs/concept/2026-11-26-shell-fit-parts.png": PROJECT + "attachments/2026-11-26-shell-fit-parts.png",
    "docs/concept/2026-11-26-shell-cutback-concept.png": PROJECT + "attachments/2026-11-26-shell-cutback-concept.png",
    "docs/concept/2026-11-26-shell-cutback-prompt.txt": PROJECT + "attachments/2026-11-26-shell-cutback-prompt.txt",
    **{"cad/review/shell/" + name: PROJECT + "attachments/" + name for name in (
        "shell-first-fit-s1.zip", "shell_installed_s1.step",
        "shell_side_cover_s1_L.stl", "shell_cheek_s1_L.stl", "shell_deck_bracket_s1.stl",
        "shell_cheek_rear_bracket_s1.stl", "shell_cheek_front_bracket_s1.stl")},
    "cad/review/shell/audit.json": PROJECT + "attachments/shell-first-fit-audit.json",
    "scripts/migrate_pi_to_jazzy.py": PROJECT + "attachments/migrate_pi_to_jazzy.py",
    "docs/concept/2026-11-08-shell-symmetric-front.png": PROJECT + "attachments/2026-11-08-shell-symmetric-front.png",
    "docs/concept/2026-11-08-shell-sloped-concept.png": PROJECT + "attachments/2026-11-08-shell-sloped-concept.png",
    "docs/concept/2026-11-25-shell-concept-update.png": PROJECT + "attachments/2026-11-25-shell-concept-update.png",
    "docs/concept/2026-11-25-shell-update-prompt.txt": PROJECT + "attachments/2026-11-25-shell-update-prompt.txt",
    "docs/concept/2026-11-25-shell-update-refinement-prompt.txt": PROJECT + "attachments/2026-11-25-shell-update-refinement-prompt.txt",
}
FIT_FILES = {"cad/out/stl/" + p["stl"]: PROJECT + "attachments/" + p["stl"]
             for p in PRINT_PARTS if p["export"] == "current"}
RETAINED_FILES = {"cad/out/stl/" + p["stl"]: PROJECT + "attachments/" + p["stl"]
                  for p in PRINT_PARTS if p["export"] == "retained"}
WORKSHOP_V2 = {
    "docs/assembly/canopy-fit.md": PROJECT + "canopy-fit.md",
    "docs/assembly/lengthwise-batteries.md": PROJECT + "lengthwise-batteries.md",
    "docs/assembly/two-battery-deck-fit.md": PROJECT + "two-battery-deck-fit.md",
    "docs/assembly/pca9685-mount-trial.md": PROJECT + "pca9685-mount-trial.md",
    **{f"docs/assembly/{name}-v2.md": PROJECT + f"{name}-v2.md"
       for name in ("assembly", "bom", "commissioning", "hardware", "telemetry")},
    "docs/assembly/2026-12-09-build-revision.md": PROJECT + "decisions/2026-12-09-build-revision.md",
    "HANDOFF.md": PROJECT + "workshop-handoff-v2.md",
    "HANDOFF-v1.md": PROJECT + "workshop-handoff-v1.md",
}
PROSE = {
    **WORKSHOP_V2,
    "docs/assembly/research-dashboard.md": PROJECT + "research-dashboard.md",
    "cad/review/openrb-bno085/README.md": PROJECT + "openrb-bno085-mounts.md",
    "docs/assembly/p0-assembly.md": GUIDE,
    "docs/assembly/p0-bom.md": BOM,
    "docs/design/physical-design-spec.md": SPEC,
    "docs/design/exterior-shell-concept.md": PROJECT + "exterior-shell-concept.md",
    "docs/design/shell-first-fit.md": PROJECT + "shell-first-fit.md",
    "docs/assembly/p0-build-review.md": REVIEW,
    "docs/assembly/s1-system-plan.md": SYSTEM,
    "docs/assembly/commissioning-procedures.md": PROJECT + "commissioning-procedures.md",
    "docs/assembly/ros2-workstation-docker.md": PROJECT + "ros2-workstation-docker.md",
    "docs/assembly/robot-connection.md": PROJECT + "robot-connection.md",
    "docs/simulation/skala-slam.md": PROJECT + "skala-slam-simulation.md",
    "cad/README.md": CAD,
    "firmware/opencr_reflex/README.md": PROJECT + "opencr-control.md",
    "software/talos/README.md": PROJECT + "pi-body-software.md",
    "docs/research/2026-10-25-audio-memory-handoff.md": AUDIO,
    "docs/design/filament-guide-adventurer-5m-pro.md": PROJECT + "2026-10-24-filament-guide-adventurer-5m-pro.md",
}
TARGETS = {
    **PROSE,
    **FIGURES,
    **FIT_FILES,
    **RETAINED_FILES,
    **SENSOR_FILES,
    **SUPPORT_FILES,
    "README.md": HOME,
    "docs/assembly/pi5-migration-audit-2026-12-01.md": PROJECT + "pi5-migration-audit-2026-12-01.md",
    "cad/staged_base.json": PARTS,
    "cad/actuator_options.json": PITCH,
    "cad/bom_r1.json": PITCH + "#R1 reference parts",
    "cad/release_p0.json": REVIEW + "#Release conditions",
    "cad/review/staged-base/REVIEW_STATUS.json": REVIEW + "#Geometry check details",
    "cad/validation/p0-s1-2026-11-02.txt": REVIEW + "#Geometry check details",
    "cad/validation/p0-s1-assembly-audit-2026-11-02.json": REVIEW + "#Assembly path check details",
    "cad/validation/p0-s1-carrier-backplate-2026-11-02.json": REVIEW + "#Carrier backplate check details",
    "cad/validation/p0-u1-2026-11-03.json": REVIEW + "#Upper mounting check details",
    "cad/validation/p0-u2-sensors-2026-11-06.json": REVIEW + "#Sensor mounting check details",
    "cad/out/SENSOR_FIT_ARTICLES.json": REVIEW + "#Sensor export details",
    "cad/sensor_parts.json": PARTS + "#Sensor mounting candidates",
    "cad/validation/p0-track-diagnosis-2026-10-28.txt": REVIEW + "#Track geometry diagnostic",
    "cad/review/staged-base/module.svg": MODULE,
    "cad/review/staged-base/base_top.svg": BASE,
    "docs/design/talos-capability-manifest.md": TALOS,
    "docs/design/filament-guide-adventurer-5m-pro.md": PROJECT + "2026-10-24-filament-guide-adventurer-5m-pro.md",
}
MD_LINK = re.compile(r"(!?)\[([^\]\n]+)\]\(([^)\n]+)\)")
WIKI_LINK = re.compile(r"!?\[\[([^\]\n]+)\]\]")
SOURCES = {}
# These source files are cited in the v1 recovery record and software notes.
REPOSITORY_REFERENCES = {
    "firmware/opencr_reflex/opencr_button_bench/opencr_button_bench.ino",
    "firmware/opencr_reflex/recovered/2026-12-01/README.md",
    "firmware/opencr_reflex/releases/2026-12-01-uart1-imu/README.md",
    "cad/vendor/robotis/opencr_rev_h_schematic.pdf",
    "software/talos/opencr_usb.py",
    "scripts/test_stationary_sensors.sh",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(name):
    data = (REPO / name).read_bytes()
    SOURCES[name] = digest(data)
    return data.decode()


def heading_text(text):
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.findall(r"^#{1,6} (.+?)\s*#*\s*$", text, re.M)


def slug(text):
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def wiki(target, label=None, embed=False):
    path, sep, anchor = target.partition("#")
    if path.endswith(".md"):
        path = path[:-3]
    return ("!" if embed else "") + "[[" + path + sep + anchor + ("|" + label if label else "") + "]]"


def convert(text, repo_name):
    def replace(match):
        embed, label, url = match.groups()
        parsed = urlsplit(url)
        if parsed.scheme:
            return match.group(0)
        resolved = ((REPO / repo_name).parent.joinpath(unquote(parsed.path)).resolve()
                    if parsed.path else (REPO / repo_name).resolve())
        try:
            name = resolved.relative_to(REPO).as_posix()
        except ValueError:
            try:
                name = resolved.relative_to(REPO.parent / "vault").as_posix()
            except ValueError:
                raise ValueError(f"Unmapped reading link in {repo_name}: {url}")
            target = name
        else:
            if name in REPOSITORY_REFERENCES:
                url = "https://github.com/c-daly/skala/blob/c52edbd8f060b1e732caa57d031cb2f96aa765bd/" + name
                return f"[{label}]({url}" + (f"#{parsed.fragment}" if parsed.fragment else "") + ")"
            if name == "cad/staged_base.py":
                return "`cad/staged_base.py` (assembly source in the Skala repository)"
            target = TARGETS[name]
        if parsed.fragment:
            headings = heading_text(resolved.read_text())
            anchor = next((h for h in headings if slug(h) == parsed.fragment), None)
            if anchor is None:
                raise ValueError(f"Missing source heading: {url}")
            target += "#" + anchor
        # Wiki aliases inside Markdown tables require an escaped pipe.
        line = text[text.rfind("\n", 0, match.start()) + 1:match.start()]
        result = wiki(target, None if embed else label, bool(embed))
        return result.replace("|", r"\|") if line.lstrip().startswith("|") else result
    return MD_LINK.sub(replace, text)


def review_date(*texts, default="2026-11-07"):
    """Keep explicit source review dates and never roll vault metadata back."""
    dates = [default]
    for text in texts:
        dates.extend(re.findall(
            r"(?:^updated:\s*|\b(?:updated|reviewed)\s+(?:\*\*)?)(\d{4}-\d{2}-\d{2})",
            text, flags=re.M | re.I))
    return max(dates)


def frontmatter(existing, body, origin, updated="2026-10-30"):
    if existing.startswith("---\n"):
        header = existing.split("\n---\n", 1)[0]
        header = re.sub(r"^updated:.*$", "updated: " + updated, header, flags=re.M)
        header = re.sub(r"^source:.*$", "source: " + json.dumps(origin), header, flags=re.M)
        if not re.search(r"^updated:", header, re.M):
            header += "\nupdated: " + updated
        if not re.search(r"^source:", header, re.M):
            header += "\nsource: " + json.dumps(origin)
    else:
        header = (f'---\ncreated: {updated}\nupdated: {updated}\ntype: reference\n'
                  'project: skala\ntags: [skala, robotics]\nsource: ' + json.dumps(origin))
    return header + "\n---\n\n" + body.strip() + "\n"


def cell(value):
    if value is None:
        return "Not selected / not recorded"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (list, dict)):
        value = json.dumps(value, ensure_ascii=False)
    value = str(value)
    if value.startswith("https://"):
        value = "[Source](" + value + ")"
    return value.replace("|", r"\|").replace("\n", "<br>")


def table(rows):
    keys = list(dict.fromkeys(key for row in rows for key in row))
    return ("| " + " | ".join(k.replace("_", " ") for k in keys) + " |\n"
            + "| " + " | ".join("---" for _ in keys) + " |\n"
            + "\n".join("| " + " | ".join(cell(row.get(k, "")) for k in keys) + " |" for row in rows) + "\n\n")


def register(value, level=2):
    """Render every field so generated reading copies cannot omit new requirements."""
    if isinstance(value, dict):
        if all(not isinstance(v, dict) and
               (not isinstance(v, list) or all(not isinstance(x, (list, dict)) for x in v))
               for v in value.values()):
            return table([{"field": ("`" + k + "`" if "/" in k else k.replace("_", " ")), "value": v}
                          for k, v in value.items()])
        out = ""
        for key, item in value.items():
            title = key.replace("_", " ").capitalize()
            if isinstance(item, (dict, list)):
                out += "#" * level + " " + title + "\n\n" + register(item, min(level + 1, 6))
            else:
                out += "**" + title + ":** " + cell(item) + "\n\n"
        return out
    if isinstance(value, list):
        if not value:
            return "None recorded.\n\n"
        if all(isinstance(x, dict) for x in value):
            if all(not isinstance(v, (dict, list)) for x in value for v in x.values()):
                return table(value)
            return "".join(register(x, level) + "---\n\n" for x in value)
        return "\n".join("- " + cell(x) for x in value) + "\n\n"
    return cell(value) + "\n\n"


def workshop_narrative(narrative):
    heading = "## 2026-12-11 — Camera servo controller and power"
    if heading not in narrative:
        narrative += ("\n\n" + heading + "\n\nThe Pi 5 commands both camera servos through a confirmed PCA9685 board. "
                      "A direct 5 V servo feed replaces the earlier converter path; the owned 5 V/3 A USB-C bank "
                      "still needs a combined Pi and servo load and connector check. "
                      + wiki(PROSE["docs/assembly/2026-12-09-build-revision.md"], "Build decision") + " · "
                      + wiki(PROJECT + "assembly-v2.md", "Assembly v2") + " · "
                      + wiki(PROJECT + "commissioning-v2.md", "Commissioning v2") + "\n")
    return re.sub(r"^updated: (\d{4}-\d\d-\d\d)$",
                  lambda m: "updated: " + max(m[1], "2026-12-11"), narrative, flags=re.M)


def refresh_skala_profile(talos):
    name = "docs/design/talos-capability-manifest.md"
    current = source(name)
    section = current.split("## Skala S1 capability plan", 1)[1].split("## Open questions", 1)[0]
    section = "## Skala S1 capability plan" + convert(section, name)
    talos, count = re.subn(r"## Skala(?:'s manifest \(prototype 0\)| S1 capability plan).*?(?=## Open questions)",
                           lambda _: section, talos, flags=re.S)
    if count != 1:
        raise ValueError("Cannot locate the existing Skala profile in the Talos note")
    return re.sub(r"^updated:.*$", "updated: " + review_date(talos, current, default="2026-12-09"), talos, flags=re.M)


def current_assembly_link(text):
    return re.sub(r"^\*\*Current guidance:\*\*.*$", lambda m: m[0].replace(
        wiki(GUIDE, "Assembly guide"), wiki(PROJECT + "assembly-v2.md", "Assembly v2")), text, flags=re.M)


def parts_build_guidance():
    return ("The original catalogs below include superseded upper parts. Use "
            + wiki(PROJECT + "bom-v2.md", "the v2 parts list") + " for print selection, "
            + wiki(PROJECT + "assembly-v2.md", "assembly v2") + " for installation and "
            + wiki(PROJECT + "hardware-v2.md", "hardware v2") + " for power and harness connections.")


def build(vault):
    out = {}
    def existing(path):
        file = vault / path
        return file.read_text() if file.exists() else ""
    def add(path, body, origin):
        updated = review_date(existing(path), body)
        if path != HOME:
            body = re.sub(r"^(# .+\n)", lambda m: m.group(1) + "\n"
                          + wiki(HOME, "Project overview") + "\n", body, count=1)
        out[path] = frontmatter(existing(path), body, origin, updated).encode()

    workstation = json.loads(source("docker/ros2/validation-2026-11-27.json"))
    if workstation["status"] != "local_validation_passed":
        raise ValueError("Workstation local validation did not pass")
    for name, expected in workstation["source_sha256"].items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError("Workstation configuration changed; revalidate: " + name)
        SOURCES[name] = expected

    simulation = json.loads(source("software/skala_sim/validation/2026-11-27/qualification.json"))
    gym = json.loads(source("software/skala_sim/validation/2026-12-08/waypoint-qualification.json"))
    scenarios = json.loads(source("software/skala_sim/validation/2026-12-08/waypoint-scenario-qualification.json"))
    lidar = json.loads(source("software/skala_sim/validation/2026-12-08/waypoint-lidar-qualification.json"))
    timed_reward = json.loads(source("software/skala_sim/validation/2026-12-08/waypoint-reward-qualification.json"))
    visible = json.loads(source("software/skala_sim/validation/2026-12-09/visible-target-qualification.json"))
    marker_drive = json.loads(source("software/skala_sim/validation/2026-12-09/marker-driving-qualification.json"))
    camera_learning = json.loads(source("software/skala_sim/validation/2026-12-09/learned-camera-qualification.json"))
    exploration = json.loads(source("software/skala_sim/validation/2026-12-09/move-exploration-qualification.json"))
    wall_layout = json.loads(source("software/skala_sim/validation/2026-12-09/wall-layout-qualification.json"))
    trial_settings = json.loads(source("software/skala_sim/validation/2026-12-09/session-parameters-qualification.json"))
    discovery = json.loads(source("software/skala_sim/validation/2026-12-09/layout-discovery-qualification.json"))
    marker_crossing = json.loads(source("software/skala_sim/validation/2026-12-09/marker-crossing-qualification.json"))
    manual_start = json.loads(source("software/skala_sim/validation/2026-12-09/manual-start-qualification.json"))
    start_controls = json.loads(source("software/skala_sim/validation/2026-12-10/start-controls-qualification.json"))
    recent_actions = json.loads(source("software/skala_sim/validation/2026-12-10/recent-actions-and-marker-placement-qualification.json"))
    toggle_visibility = json.loads(source("software/skala_sim/validation/2026-12-10/recent-actions-visibility-qualification.json"))
    marker_memory = json.loads(source("software/skala_sim/validation/2026-12-10/marker-memory-qualification.json"))
    trial_dictionary = json.loads(source("software/skala_sim/validation/2026-12-10/trial-action-dictionary-qualification.json"))
    search_coverage = json.loads(source("software/skala_sim/validation/2026-12-10/search-coverage-qualification.json"))
    qualifications = (simulation, gym, scenarios, lidar, timed_reward, visible, marker_drive, camera_learning,
                      exploration, wall_layout, trial_settings, discovery, marker_crossing, manual_start, start_controls,
                      recent_actions, toggle_visibility, marker_memory, trial_dictionary, search_coverage)
    if any(receipt["status"] != "passed" for receipt in qualifications):
        raise ValueError("Simulation qualification did not pass")
    # Newer experiments exercise updated sources. Preserve every historical run's artifacts.
    expected_sources = {}
    for receipt in qualifications:
        expected_sources.update(receipt["source_sha256"])
    expected_artifacts = {name: value for receipt in qualifications for name, value in receipt["artifact_sha256"].items()}
    for name, expected in {**expected_sources, **expected_artifacts}.items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError("Simulation evidence changed; revalidate: " + name)
        SOURCES[name] = expected

    shell = json.loads(source("cad/review/shell/audit.json"))
    if shell["failures"]:
        raise ValueError("Shell geometry audit failed")
    for name, expected in shell["source_sha256"].items():
        if digest((REPO/name).read_bytes()) != expected:
            raise ValueError("Shell audit source changed; rebuild: " + name)
        SOURCES[name] = expected
    for name, result in shell["parts"].items():
        for extension in ("stl", "step"):
            path = "cad/review/shell/" + name + "." + extension
            if digest((REPO/path).read_bytes()) != result[extension + "_sha256"]:
                raise ValueError("Shell export changed: " + path)
            SOURCES[path] = result[extension + "_sha256"]
    installed = "cad/review/shell/shell_installed_s1.step"
    if digest((REPO/installed).read_bytes()) != shell["installed_step_sha256"]:
        raise ValueError("Installed shell STEP changed")
    preview = json.loads(source("cad/review/shell/preview.json"))
    for name, expected in {**preview["sources"], **preview["outputs"]}.items():
        if digest((REPO/name).read_bytes()) != expected:
            raise ValueError("Shell preview changed; regenerate: " + name)
        SOURCES[name] = expected

    catalog = json.loads(source("cad/print_parts.json"))
    sensor_catalog = json.loads(source("cad/sensor_parts.json"))
    for repo_name in ("docs/assembly/p0-assembly.md", "docs/assembly/p0-bom.md"):
        lines = source(repo_name).splitlines()
        for part in catalog:
            if not any(line.startswith("| " + part["id"] + " ") and part["name"] in line and part["stl"] in line for line in lines):
                raise ValueError(f'Part name/filename mismatch in {repo_name}: {part["id"]}')
        for part in sensor_catalog:
            if not any(line.startswith("| " + part["id"] + " ") and part["name"] in line and part["stl"] in line for line in lines):
                raise ValueError(f'Sensor name/filename mismatch in {repo_name}: {part["id"]}')
    for repo_name, target in PROSE.items():
        body = source(repo_name)
        if target == REVIEW:
            body = body.replace(
                "; the [run log](../../cad/validation/p0-s1-2026-11-02.txt) preserves the output.",
                ". Individual results, limitations and source hashes are included below.")
        if target == AUDIO:
            body = body.replace(
                "The [Cliste evidence index](../../../cliste/docs/audio-compatibility/README.md)\n"
                "and [latest result](../../../cliste/docs/audio-compatibility/sequence-result.md)\n"
                "provide methods, all conditions, figures, saved-home replay and original failures.",
                "The [[10-projects/cliste/experiments/2026-10-25-audio-sequence-results|Cliste sequence result]]\n"
                "summarizes the measured outcome. Full methods, figures and replay commands live in\n"
                "`docs/audio-compatibility/` in the Cliste repository.")
            body = body.replace(
                "Use the native API or the [documented CLI command](../../../cliste/docs/audio-compatibility/sequence-result.md#cost-use-and-validation)",
                "Use the native API or the CLI command documented in the Cliste repository's\n"
                "`docs/audio-compatibility/sequence-result.md`, under ‘Cost, use and validation’,")
        body = convert(body, repo_name)
        if target == REVIEW:
            system_sources = json.loads(source("cad/vendor/system_sources.json"))
            for entry in system_sources["sources"]:
                name = "cad/vendor/" + entry["file"]
                if digest((REPO / name).read_bytes()) != entry["sha256"]:
                    raise ValueError(f"System source differs from reviewed copy: {name}")
                SOURCES[name] = entry["sha256"]
            receipt = json.loads(source("cad/review/staged-base/REVIEW_STATUS.json"))
            # A stale receipt must not be published as evidence for current sources.
            for name, expected in receipt["source_sha256"].items():
                if digest((REPO / "cad" / name).read_bytes()) != expected:
                    raise ValueError(f"Review receipt is stale: cad/{name}")
                SOURCES["cad/" + name] = expected
            body += "\n## Geometry check details\n\n" + register(receipt, 3)
            audit = json.loads(source("cad/validation/p0-s1-assembly-audit-2026-11-02.json"))
            for name, expected in audit["source_sha256"].items():
                if digest((REPO / name).read_bytes()) != expected:
                    raise ValueError(f"Assembly audit is stale: {name}")
                SOURCES[name] = expected
            if audit["failures"]:
                raise ValueError("Assembly path audit contains unresolved failures")
            body += "\n## Assembly path check details\n\n" + register(audit, 3)
            backplate = json.loads(source("cad/validation/p0-s1-carrier-backplate-2026-11-02.json"))
            for name, expected in backplate["source_sha256"].items():
                if digest((REPO / name).read_bytes()) != expected:
                    raise ValueError(f"Carrier backplate check is stale: {name}")
                SOURCES[name] = expected
            if any(case["accepted"] != case["expected_accept"] for case in backplate["cases"]):
                raise ValueError("Carrier backplate regression contains a failure")
            body += "\n## Carrier backplate check details\n\n" + register(backplate, 3)
            upper = json.loads(source("cad/validation/p0-u1-2026-11-03.json"))
            for name, expected in upper["source_sha256"].items():
                if digest((REPO / name).read_bytes()) != expected:
                    raise ValueError(f"Upper mounting audit is stale: {name}")
                SOURCES[name] = expected
            if upper["failures"]:
                raise ValueError("Upper mounting audit contains unresolved failures")
            body += "\n## Upper mounting check details\n\n" + register(upper, 3)
            sensors = json.loads(source("cad/validation/p0-u2-sensors-2026-11-06.json"))
            for name, expected in sensors["source_sha256"].items():
                if digest((REPO / name).read_bytes()) != expected:
                    raise ValueError(f"Sensor mounting audit is stale: {name}")
                SOURCES[name] = expected
            if sensors["failures"]:
                raise ValueError("Sensor mounting audit contains unresolved failures")
            body += "\n## Sensor mounting check details\n\n" + register(sensors, 3)
            body += "\n## Sensor export details\n\n" + register(json.loads(source("cad/out/SENSOR_FIT_ARTICLES.json")), 3)
            body += "\n## Track geometry diagnostic\n\n```text\n" + source("cad/validation/p0-track-diagnosis-2026-10-28.txt").rstrip() + "\n```\n"
        add(target, body, "Skala repository " + repo_name + "; generated vault reading copy")

    data = json.loads(source("cad/staged_base.json"))
    add(PARTS, "# Skala parts and interfaces\n\n"
        "These are the active S0/S1 counts and configured interfaces. Four-module counts cover propulsion, not complete powered joints. "
        "Later two-pitch layouts and four legs with pitch/lateral movement are compared in "
        + wiki(SPEC + "#Form-factor choices and joint counts", "the development-layout table") + "; these lower fit articles do not qualify those future loads. "
        + parts_build_guidance() + "\n\n"
        + "## Printed part filenames\n\n"
        + table([{"id": p["id"], "name": p["name"], "file": wiki(PROJECT + "attachments/" + p["stl"], p["stl"]), "identification": p["identify"]} for p in catalog])
        + register(data) + "\n## Sensor mounting candidates\n\n"
        + table([{**p, "stl": wiki(PROJECT + "attachments/" + p["stl"], p["stl"])} for p in sensor_catalog]),
        "Skala repository cad/staged_base.json, cad/print_parts.json and cad/sensor_parts.json; generated tables")
    data = json.loads(source("cad/actuator_options.json"))
    add(PITCH, "# Later tracked-leg actuator comparison\n\n"
        "Development options beyond S1: budget DIY BLDC/cycloidal joints, integrated brushless robot joints, and high-end aspirational Dynamixels. "
        "The destination is four powerful tracked legs with pitch and lateral movement; two-pitch layouts are possible intermediate stages. "
        "Bare BLDC motors need external phase-driver channels; integrated robot joints contain their motor drivers. "
        "Read " + wiki(SPEC + "#Options from budget to aspirational", "the cost-tier comparison") + ", "
        + wiki(SPEC + "#Form-factor choices and joint counts", "the form-factor and quantity comparison") + ", "
        + wiki(SPEC + "#BLDC fit and power screen", "the fit/power screen") + " and "
        + wiki(SPEC + "#If BLDC cycloidal pitch is selected", "the required project changes") + " before selecting parts. "
        "Prices below retain their recorded date; the separately labelled proposal prices are unverified, and no complete joint cost is established.\n\n"
        + register(data) + "## R1 reference parts\n\n"
        "This retained engineering comparison is not an approved purchase list.\n\n"
        + register(json.loads(source("cad/bom_r1.json")), 3),
        "Skala repository cad/actuator_options.json and cad/bom_r1.json; generated tables")

    figure_receipt = json.loads(source("docs/assembly/figures/s1-figure-sources.json"))
    for name, expected in figure_receipt["source_sha256"].items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError(f"Assembly figures are stale: {name}")
        SOURCES[name] = expected
    upper_figures = json.loads(source("docs/assembly/figures/u1-figure-sources.json"))
    for name, expected in upper_figures["source_sha256"].items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError(f"Upper assembly figures are stale: {name}")
        SOURCES[name] = expected
    sensor_figures = json.loads(source("docs/assembly/figures/u2-figure-sources.json"))
    for name, expected in sensor_figures["source_sha256"].items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError(f"Sensor figures are stale: {name}")
        SOURCES[name] = expected
    completed_view = json.loads(source("docs/assembly/figures/u2-04-completed-assembly-sources.json"))
    for name, expected in completed_view["source_sha256"].items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError(f"Completed assembly view is stale: {name}")
        SOURCES[name] = expected
    completed_svg = "docs/assembly/figures/" + completed_view["figure"]
    if digest((REPO / completed_svg).read_bytes()) != completed_view["output_sha256"]:
        raise ValueError("Completed assembly SVG differs from its receipt")
    camera_figures = json.loads(source("docs/assembly/figures/u2-camera-assembly-sources.json"))
    for name, expected in camera_figures["source_sha256"].items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError(f"Camera assembly figures are stale: {name}")
        SOURCES[name] = expected
    for filename, expected in camera_figures["output_sha256"].items():
        if digest((REPO / "docs/assembly/figures" / filename).read_bytes()) != expected:
            raise ValueError(f"Camera assembly SVG differs from its receipt: {filename}")
    lidar_figures = json.loads(source("docs/assembly/figures/u2-lidar-assembly-sources.json"))
    for name, expected in lidar_figures["source_sha256"].items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError(f"LiDAR assembly figures are stale: {name}")
        SOURCES[name] = expected
    for filename, expected in lidar_figures["output_sha256"].items():
        if digest((REPO / "docs/assembly/figures" / filename).read_bytes()) != expected:
            raise ValueError(f"LiDAR assembly SVG differs from its receipt: {filename}")
    for name, target in FIGURES.items():
        data = (REPO / name).read_bytes()
        ElementTree.fromstring(data)
        SOURCES[name] = digest(data)
        out[target] = data
    for name, target in SUPPORT_FILES.items():
        data = (REPO / name).read_bytes()
        SOURCES[name] = digest(data)
        out[target] = data
    fit = json.loads(source("cad/out/FIT_ARTICLES.json"))
    for name, expected in fit["source_sha256"].items():
        if digest((REPO / "cad" / name).read_bytes()) != expected:
            raise ValueError(f"Fit articles are stale: {name}")
        SOURCES["cad/" + name] = expected
    for name, target in FIT_FILES.items():
        data = (REPO / name).read_bytes()
        article = fit["parts"][Path(name).stem]
        if not article.get("stl_validation", {}).get("closed_single_solid"):
            raise ValueError(f"Fit STL has no closed-solid validation: {name}")
        if digest(data) != article["stl_sha256"]:
            raise ValueError(f"Fit STL differs from receipt: {name}")
        SOURCES[name] = digest(data)
        out[target] = data

    sensor_fit = json.loads(source("cad/out/SENSOR_FIT_ARTICLES.json"))
    for name, expected in sensor_fit["source_sha256"].items():
        if digest((REPO / name).read_bytes()) != expected:
            raise ValueError(f"Sensor fit articles are stale: {name}")
        SOURCES[name] = expected
    for name, target in SENSOR_FILES.items():
        data = (REPO / name).read_bytes()
        article = sensor_fit["parts"][Path(name).stem]
        if not article.get("stl_validation", {}).get("closed_single_solid") or digest(data) != article["stl_sha256"]:
            raise ValueError(f"Sensor STL lacks matching closed-solid validation: {name}")
        SOURCES[name] = digest(data)
        out[target] = data

    # These are named retained files, not newly qualified fit articles.
    for name, target in RETAINED_FILES.items():
        data = (REPO / name).read_bytes()
        SOURCES[name] = digest(data)
        out[target] = data

    # One maintained progress/navigation source, not a chain of dated replacements.
    home = convert(source("README.md"), "README.md")
    home += "\n## Decision history\n\n" + wiki(NARRATIVE, "Dated narrative") + (
        " records earlier choices and corrections. Historical decisions are not current build instructions.\n")
    add(HOME, home, "Skala repository README.md; generated project overview")

    narrative = existing(NARRATIVE)
    intro = ("Skala is being developed toward four powered tracked flippers and stair climbing. "
             "The first useful research vehicle uses two fixed track modules with Pi/OpenCR, LiDAR, camera and audio input. "
             "Current instructions live in the repo; dated entries below record decisions at the time.")
    replacement = ("These dated entries preserve decisions and corrections at the time they occurred. "
                   "Older dimensions, purchase suggestions, torque assumptions and unfinished-work statements below "
                   "are historical, not current instructions. Use "
                   + wiki(HOME, "the current project overview") + " for progress, next steps and maintained build documents.")
    if intro in narrative:
        narrative = narrative.replace(intro, replacement)
    elif replacement not in narrative:
        raise ValueError("Cannot locate narrative introduction")
    heading = "## 2026-11-07 — Owned power banks and one project overview"
    if heading not in narrative:
        narrative += ("\n\n" + heading + "\n\n"
            "Several 5 V/3 A USB power banks are available. Current planning reuses one for the Pi and its downstream sensors; "
            "the owned LB-012 remains the drive/head source. No new compute bank or converter is required. "
            "The 2.85 A worksheet is an estimate, not evidence that 3 A is inadequate. "
            "Select the actual bank and cable using fit, loaded voltage, temperature, runtime and shutdown checks. "
            "WM8960 takes 5 V/GND through the Pi's 40-pin header, with no separate power lead. "
            "Keep a purchased Pololu head regulator if present; Hobbywing is a lower-cost candidate if one still needs buying. "
            "The single-battery/DFRobot option is retained only as an evaluated alternative. "
            "The vault landing page now collects physical construction, CAD, software, power and commissioning progress "
            "with links to each maintained source. Partial assembly and the prior TurtleBot3 installations are recorded "
            "separately from uncompleted Skala qualification. See " + wiki(HOME, "the project overview") + ".\n")
    narrative = workshop_narrative(narrative)
    latest = max(re.findall(r"^## (\d{4}-\d{2}-\d{2})\b", narrative, re.M))
    narrative = re.sub(r"^updated:.*$", "updated: " + latest, narrative, flags=re.M)
    out[NARRATIVE] = narrative.encode()

    # Keep dated evidence, but remove stale 'accepted' status and broken navigation.
    history = {
        "2026-10-24-prototype-0-from-turtlebot3-parts.md": (
            "superseded",
            "The original pitching-front-arm/passive-skid configuration, zero-new-parts claim and stall-torque "
            "margin are superseded. Current construction uses two fixed tracks; no pitch motor is selected or "
            "qualified. The dated text below is retained as the decision record, not a purchasing or load-rating instruction."),
        "2026-10-24-pla-first-tpu-only-new-filament.md": (
            "historical",
            "PLA-first remains a fit-prototyping approach. The broad material-adequacy assertions below do not "
            "qualify structural strength, creep or temperature. Current S1 uses owned ICT-01 links; printed TPU "
            "treads are not a baseline requirement. Use the current guide and filament guidance for each part."),
        "2026-10-24-parametric-code-cad-as-source.md": (
            "historical",
            "Code-based CAD and cad/out remain the workflow. The single-params.py and assembly_p0.py description "
            "below belongs to the superseded articulated model. Current build.py calls the lower/board and sensor "
            "exporters; the CAD workflow identifies their source files and receipts.")
    }
    for name, (status, explanation) in history.items():
        path = PROJECT + "decisions/" + name
        old = existing(path)
        if not old:
            raise ValueError("Missing historical decision: " + path)
        old = re.sub(r"^status:.*$", "status: " + status, old, flags=re.M)
        old = re.sub(r"^" + re.escape("**Status:**") + r".*$", "**Status:** " + status.capitalize(), old, flags=re.M)
        old = re.sub(r"^" + re.escape("**Full text:**") + r".*$", "**Current guidance:** "
                     + wiki(SPEC, "Physical design") + " and "
                     + wiki(PROJECT + "assembly-v2.md", "Assembly v2"), old, flags=re.M)
        # Normalize old relative wiki links so the whole project can be validated.
        def historical_link(match):
            target, _, label = match.group(1).partition("|")
            if target.startswith("10-projects/"):
                return match.group(0)
            target = (REPO / Path(path).parent / target).resolve().relative_to(REPO).as_posix()
            return wiki(target, label or None)
        old = WIKI_LINK.sub(historical_link, old)
        notice = "**Current applicability (2026-11-07):**"
        if notice not in old:
            marker = "\n## Decision\n"
            if marker not in old:
                raise ValueError("Missing decision section: " + path)
            old = old.replace(marker, "\n" + notice + " " + explanation + " See "
                              + wiki(HOME, "current progress") + " and " + wiki(CAD, "CAD workflow")
                              + ".\n" + marker, 1)
        out[path] = current_assembly_link(old).encode()

    talos = existing(TALOS)
    # Retire stale Skala implementation and power-off claims in the shared design context.
    for before, after in (
        ("Skala is the first body written against it.", "Skala is a planned body integration; its repository currently contains requirements, not a live body implementation."),
        ("This note belongs to talos (the LOGOS hardware-interface layer) and is mirrored here because skala is the first body written against it. Design date 2026-10-24; editable original https://claude.ai/artifact/Bpau2znAarDhkKruEdU6iF.", "The generic interface proposal dates from 2026-10-24; it is historical design context, not an assessment of the current shared Talos implementation. The Skala S1 profile below is maintained with the current robot decisions (reviewed 2026-11-07). Reuse and check the actual maintained Talos interfaces before implementing the Skala adapter; do not build a competing protocol from this earlier sketch."),
        ("Skala's `climb_step` will be a scripted state machine over IMU pitch and servo current; a later body might offer a behaviour backed by a policy network.", "A future articulated Skala could offer a `climb_step` behavior, using feedback available from its eventual qualified joints. It is outside current S1 scope; XL430 inferred load is not measured current. A different body might offer a behavior backed by a policy network."),
        ("link to the agent lost; the body holds position and stops drives on its own", "link lost; Skala stops and disarms locally. Power-off position holding is not provided"),
        ("These need a decision before the manifest schema becomes code. None blocks the OpenCR firmware.", "The questions below were recorded with the original 2026-10-24 interface proposal. They are historical design questions, not a claim that current Talos lacks a schema or transport. Resolve Skala's remaining adapter choices against the maintained shared implementation and the current S1 system plan."),
        ("What to do next, in order: settle the first two questions, write `manifest.py` with the four kinds and a validator, write skala's manifest as its test fixture, then write the OpenCR firmware against the actuators and sensors it must expose.", "Current Skala sequence: preserve and inventory the existing hardware software, qualify stationary sensors and power/stop behavior, adapt two-track control, then map the exercised devices into the maintained Talos interfaces. Implement a Skala-specific adapter and recorder where needed; do not assume a new shared manifest schema or library is required."),
    ):
        talos = talos.replace(before, after)
    talos = refresh_skala_profile(talos)
    talos = re.sub(r"^source:.*$", 'source: "Talos design note; Skala profile refreshed from Skala repository docs/design/talos-capability-manifest.md"', talos, flags=re.M)
    out[TALOS] = talos.encode()
    return out


def contained(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes root: {relative}")
    return path


def validate(out, vault):
    count = 0
    def content(path):
        return out[path] if path in out else contained(vault, path).read_bytes()
    for name, data in out.items():
        if not name.endswith(".md"):
            continue
        text = re.sub(r"```.*?```", "", data.decode(), flags=re.S)
        for _, _, url in MD_LINK.findall(text):
            if not urlsplit(url).scheme:
                raise ValueError(f"Non-vault reading link in {name}: {url}")
        for link in WIKI_LINK.findall(text):
            target = link.replace(r"\|", "|").split("|", 1)[0]
            path, _, anchor = target.partition("#")
            if not path:
                path = name
            elif not Path(path).suffix:
                path += ".md"
            # Older contextual pages may use unique basename links.
            if "/" not in path:
                matches = sorted(set([p for p in out if Path(p).name == path] +
                    [p.relative_to(vault).as_posix() for p in vault.rglob(path)]))
                if len(matches) != 1:
                    raise ValueError(f"Ambiguous or missing note in {name}: {target}")
                path = matches[0]
            target_data = content(path)
            if anchor and anchor not in heading_text(target_data.decode()):
                raise ValueError(f"Missing Obsidian heading in {name}: {target}")
            count += 1
    return count


def build_workshop(vault):
    """Render the workshop manuals and their referenced assets independently of historical CAD audits."""
    out = {}
    related = ("cad/review/openrb-bno085/README.md", "cad/README.md", "docs/design/physical-design-spec.md",
               "docs/design/filament-guide-adventurer-5m-pro.md", "docs/design/exterior-shell-concept.md",
               "docs/assembly/ros2-workstation-docker.md", "docs/simulation/skala-slam.md")
    documents = {**WORKSHOP_V2, "README.md": HOME, **{name: PROSE[name] for name in related}}
    assets = {target: name for name, target in
              {**FIGURES, **FIT_FILES, **RETAINED_FILES, **SENSOR_FILES, **SUPPORT_FILES}.items()}
    for name, target in documents.items():
        body = convert(source(name), name)
        if target == HOME:
            body += "\n## Decision history\n\n" + wiki(NARRATIVE, "Dated narrative") + "\n"
        else:
            body = body.replace("\n", "\n\n" + wiki(HOME, "Project overview") + "\n", 1)
        existing = (vault / target).read_text() if (vault / target).exists() else ""
        out[target] = frontmatter(existing, body, "Skala repository " + name,
                                  review_date(existing, body, default="2026-12-09")).encode()
        for link in WIKI_LINK.findall(body):
            path = link.replace(r"\|", "|").split("|", 1)[0].split("#", 1)[0]
            if path in assets and path not in out:
                data = (REPO / assets[path]).read_bytes()
                SOURCES[assets[path]] = digest(data)
                out[path] = data
    # Preserve annotations, historical URLs and appended evidence in existing vault copies.
    for name in ("docs/assembly/p0-assembly.md", "docs/assembly/p0-bom.md", "docs/assembly/s1-system-plan.md",
                 "docs/assembly/commissioning-procedures.md", "docs/assembly/robot-connection.md",
                 "docs/assembly/research-dashboard.md", "docs/assembly/p0-build-review.md",
                 "firmware/opencr_reflex/README.md", "software/talos/README.md"):
        target = PROSE[name]
        file = vault / target
        if file.exists():
            title, notice, _ = source(name).split("\n\n", 2)
            text = file.read_text()
            banner = convert(notice, name)
            if banner not in text:
                # Refresh an existing deprecation notice without duplicating it.
                text, count = re.subn(r"^# .+$(?:\n\n\*\*Deprecated v1\.\*\*[^\n]*)?",
                                      lambda _: title + "\n\n" + banner,
                                      text, count=1, flags=re.M)
                if count != 1:
                    raise ValueError("Cannot locate historical title in " + target)
            out[target] = text.encode()
    out[NARRATIVE] = workshop_narrative((vault / NARRATIVE).read_text()).encode()
    out[TALOS] = refresh_skala_profile((vault / TALOS).read_text()).encode()
    parts = (vault / PARTS).read_text()
    parts = re.sub(r"Deck/OpenCR/bare-Pi hardware is specified in the guide and BOM\.[^\n]*",
                   lambda _: parts_build_guidance(), parts, count=1)
    out[PARTS] = parts.encode()
    for path in (vault / PROJECT / "decisions").glob("*.md"):
        old = path.read_text()
        revised = current_assembly_link(old)
        if revised != old:
            out[path.relative_to(vault).as_posix()] = revised.encode()
    return out


def prepare(stage, vaults, builder=build):
    out = builder(vaults[0])
    manifest = {"vaults": {}, "sources": SOURCES, "files": {}}
    counts = {}
    for vault in vaults:
        counts[str(vault)] = validate(out, vault)
        before = {}
        for name in out:
            file = contained(vault, name)
            before[name] = digest(file.read_bytes()) if file.exists() else None
            # Never overwrite a different edit in the viewing peer.
            primary = vaults[0] / name
            if file.exists() and primary.exists() and file.read_bytes() != primary.read_bytes():
                raise ValueError(f"Vault peers differ; reconcile before export: {name}")
        manifest["vaults"][str(vault)] = before
    for name, data in out.items():
        file = contained(stage / "files", name)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        manifest["files"][name] = digest(data)
    stage.mkdir(parents=True, exist_ok=True)
    (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"staged": str(stage), "files": len(out), "vault_links_checked": counts}, indent=2))


def apply(stage):
    manifest = json.loads((stage / "manifest.json").read_text())
    out = {name: contained(stage / "files", name).read_bytes() for name in manifest["files"]}
    for name, data in out.items():
        if digest(data) != manifest["files"][name]:
            raise ValueError(f"Prepared file changed: {name}")
    for name, expected in manifest["sources"].items():
        if digest(contained(REPO, name).read_bytes()) != expected:
            raise ValueError(f"Repository source changed; regenerate: {name}")
    for root, before in manifest["vaults"].items():
        vault = Path(root)
        validate(out, vault)
        for name, expected in before.items():
            file = contained(vault, name)
            actual = digest(file.read_bytes()) if file.exists() else None
            if actual not in (expected, manifest["files"][name]):
                raise ValueError(f"Vault edit since preparation; preserved: {file}")
    changed = 0
    for root in manifest["vaults"]:
        for name, data in out.items():
            file = contained(Path(root), name)
            if file.exists() and file.read_bytes() == data:
                continue
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
            changed += 1
    for root in manifest["vaults"]:
        for name, expected in manifest["files"].items():
            if digest((Path(root) / name).read_bytes()) != expected:
                raise ValueError(f"Installed copy differs: {root}/{name}")
    print(f"Applied {changed} file updates; both vault copies match the validated bundle.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--vault", type=Path, action="append")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--workshop-v2", action="store_true", help="stage v2 workshop manuals and linked assets")
    args = parser.parse_args()
    if args.apply:
        apply(args.stage.resolve())
    elif args.vault:
        prepare(args.stage.resolve(), [p.resolve() for p in args.vault], build_workshop if args.workshop_v2 else build)
    else:
        parser.error("--vault is required when preparing a bundle")


if __name__ == "__main__":
    main()
