#!/usr/bin/env python3
"""Export single-board JLC pre-CAM packages without changing KiCad sources."""

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree


HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "order/insect_tag_v8.3_jlc_order.zip"
PROJECTS = {"hagalu-fold": "hagalu_fold", "hagalu-straight": "hagalu_straight", "irulu": "irulu_337_flex"}
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
EXTENSIONS = {".gtl", ".gbl", ".gtp", ".gbp", ".gto", ".gbo", ".gts", ".gbs", ".gm1", ".gbrjob"}
CLI = os.environ.get("KICAD_CLI") or shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"


def run(*args):
    proc = subprocess.run([CLI, *map(str, args)], capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(f"KiCad failed ({proc.returncode}): {' '.join(map(str, args))}\n{proc.stderr}\n{proc.stdout}")
    return proc.stdout.strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plated_pins(gerber, number="1"):
    """Read tagged copper flashes from the KiCad 7 pilot or KiCad 10 export."""
    if "%FSLAX46Y46*%" not in gerber or "%MOMM*%" not in gerber:
        raise ValueError("unsupported Gerber coordinate format")
    points = defaultdict(list)
    ref = None
    for line in gerber.splitlines():
        if "TO.P," in line:
            fields = line.split("TO.P,", 1)[1].split("*", 1)[0].split(",")
            ref = fields[0] if fields[1] == number else None
        elif "TD*" in line or "TD.P*" in line:
            ref = None
        elif ref and (m := re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*", line)):
            points[ref].append(tuple(int(coord) / 1e6 for coord in m.groups()))
            ref = None
    return points


def pad_angle(point, x, y):
    dx, dy = point[0] - x, point[1] - y
    if math.hypot(dx, dy) < 0.02:
        raise ValueError("pin 1 overlaps the placement origin")
    return math.degrees(math.atan2(dy, dx))


def require_empty_bottom_paste(gerber):
    if "%TF.FileFunction,Paste,Bot*%" not in gerber or "M02*" not in gerber:
        raise ValueError("unexpected bottom paste plot format")
    if re.search(r"(?m)^G36\*|D(?:01|03)\*\s*$", gerber):
        raise ValueError("bottom paste contains a region, drawn stroke or pad flash; all three jobs are top SMT only")


def component_nets(gerber, designator):
    pad, net = None, None
    found = {}
    for line in gerber.splitlines():
        if line.startswith("%TO.P,"):
            ref, number, *_ = line.removeprefix("%TO.P,").split("*")[0].split(",")
            pad = number if ref == designator else None
        elif line.startswith("%TO.N,"):
            net = line.removeprefix("%TO.N,").split("*")[0].removeprefix("/")
        elif line.startswith("%TD*"):
            pad, net = None, None
        elif line.endswith("D03*") and pad:
            found[pad] = net
    return found


def plated_drills(data):
    tools = {tool: float(d) for tool, d in re.findall(r"^(T\d+)C([.\d]+)$", data, re.M)}
    active = None
    holes = {}
    for line in data.splitlines():
        if line in tools:
            active = tools[line]
        elif m := re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", line):
            point = tuple(map(float, m.groups()))
            if active is None or point in holes:
                raise ValueError(f"Invalid plated drill hit {point}")
            holes[point] = active
    return holes


def check_drill_alignment(gerber, holes):
    via_tools = set(re.findall(r"%TA\.AperFunction,ViaPad\*%\n%ADD(\d+)", gerber))
    active = None
    vias = []
    for line in gerber.splitlines():
        if m := re.fullmatch(r"D(\d+)\*", line):
            active = m[1]
        elif active in via_tools and (m := re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*", line)):
            vias.append(tuple(int(coord) / 1e6 for coord in m.groups()))
    header = [plated_pins(gerber, str(pin))["J1"] for pin in range(1, 5)]
    if any(len(points) != 1 for points in header):
        raise ValueError("Each face must carry the four programming-hole lands")
    pins = [points[0] for points in header]
    header_holes = [xy for xy, diameter in holes.items() if diameter == .8]
    if len(header_holes) != 4 or any(sum(math.dist(p, h) < .0008 for h in header_holes) != 1 for p in pins):
        raise ValueError("The four 0.8 mm drills disagree with the four J1 lands")
    # Excellon rounds to 1 µm. Every other hole must be a plated via.
    other_holes = [xy for xy, diameter in holes.items() if diameter != .8]
    if len(vias) != len(other_holes) or any(sum(math.dist(h, v) < .0008 for v in vias) != 1 for h in other_holes):
        raise ValueError("Plated via drills disagree with the plotted via lands")


def check_bottom_coverlay(mask, copper, form):
    # A covered bend and covered underside vias have no apertures in this plot.
    # Account for the removable header as well as the retained hand-bond lands.
    expected = {"J1": [copper[str(pin)]["J1"][0] for pin in range(1, 5)]}
    if form == "irulu":
        expected["BT1"] = copper["2"]["BT1"]
    else:
        expected.update({ref: copper["1"][ref] for ref in ("AE1", "AE2")})
    openings = defaultdict(list)
    component = None
    for line in mask.split("G04 APERTURE END LIST*", 1)[-1].splitlines():
        if line.startswith("%TO.C,"):
            component = line[6:].split("*", 1)[0]
        elif line.startswith("%TD*"):
            component = None
        elif m := re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*", line):
            openings[component].append(tuple(int(value)/1e6 for value in m.groups()))
        elif line.startswith("G36") or line.endswith(("D01*", "D03*")):
            raise ValueError(f"{form}: unexpected bottom coverlay feature {line}")
    if {ref: sorted(points) for ref, points in openings.items()} != {ref: sorted(points) for ref, points in expected.items()}:
        raise ValueError(f"{form}: bottom coverlay openings differ from the designated hand bonds and J1")


def pilot_reference(variant):
    with zipfile.ZipFile(PILOT) as archive:
        prefix = "insect_tag_v8_combined_panel"
        placement = csv.DictReader(archive.read(prefix + "_pos.csv").decode().splitlines())
        bom = csv.DictReader(archive.read(prefix + "_bom.csv").decode().splitlines())
        codes = {ref: row["LCSC"] for row in bom for ref in row["Designator"].split(",")}
        with zipfile.ZipFile(io.BytesIO(archive.read(prefix + "_gerbers.zip"))) as gerbers:
            pins = plated_pins(gerbers.read("gerber/" + prefix + "-CuTop.gtl").decode())
    result = {}
    for row in placement:
        ref, tag, copy = row["Designator"].rsplit("_", 2)
        if tag != variant or copy != "1":
            continue
        x, y = float(row["Mid X"]), float(row["Mid Y"])
        point = min(pins[ref], key=lambda p: math.dist(p, (x, y)))
        if row["Layer"] != "T" or math.dist(point, (x, y)) > 2:
            raise ValueError(f"pilot placement and Gerber disagree on {row['Designator']}")
        result[ref] = (codes[row["Designator"]], pad_angle(point, x, y) - float(row["Rotation"]))
    if len(result) != (14 if variant == "S6" else 6):
        raise ValueError(f"incomplete {variant} pilot BOM")
    return result


def csv_rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, header, rows):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def write_assembly(board, work, output, copper, reference):
    raw_bom = work / "schematic.csv"
    fields = "Reference,Value,Footprint,LCSC"
    run("sch", "export", "bom", "--fields", fields, "--labels", fields, "--exclude-dnp",
        "--ref-range-delimiter", "", "-o", raw_bom, board.with_suffix(".kicad_sch"))
    raw_pos = work / "board.csv"
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
        "--use-drill-file-origin", "--exclude-dnp", "-o", raw_pos, board)
    bom = csv_rows(raw_bom)
    positions = {r["Ref"]: r for r in csv_rows(raw_pos)}
    hagalu = "PD1" in reference
    expected = {ref: details[0] for ref, details in reference.items()}
    if not hagalu:
        expected.update({"SW1": "C42371121", "R2": "C142017", "R3": "C274342", "C3": "C48986290"})
        top_copper = next((work / "gerber").glob("*.gtl")).read_text()
        expected_nets = {"SW1": {"VCC", "SW_RAW"}, "R2": {"GPIO2", "GND"}, "R3": {"SW_RAW", "GPIO2"},
                         "C3": {"GPIO2", "GND"}}
        for ref, nets in expected_nets.items():
            pads = component_nets(top_copper, ref)
            if set(pads) != {"1", "2"} or set(pads.values()) != nets:
                raise ValueError(f"{board.stem}: passive motion input has wrong {ref} pad nets: {pads}")
        if component_nets(top_copper, "U1").get("10") != "GPIO2":
            raise ValueError(f"{board.stem}: motion output does not reach IN100 GPIO2 at pin 10")
    if {r["Reference"] for r in bom} != set(expected) or len(bom) != len(expected):
        raise ValueError(f"{board.stem}: populated references differ from the selected design")
    groups = defaultdict(list)
    placement = []
    witness = []
    for row in bom:
        ref = row["Reference"]
        raw = positions[ref]
        package = row["Footprint"].split(":")[-1]
        expected_code = expected[ref]
        if (row["LCSC"], package, row["Value"]) != (expected_code, raw["Package"], raw["Val"]):
            raise ValueError(f"{board.stem} {ref}: archive, schematic and board BOM disagree")
        groups[(row["Value"], package, row["LCSC"])].append(ref)
        side = raw["Side"]
        if side != "top":
            raise ValueError(f"{board.stem}: purchased part {ref} is on {side}; all three jobs require top SMT")
        x, y, rot = (float(raw[k]) for k in ("PosX", "PosY", "Rot"))
        jlc_rot = rot % 360
        pin, = copper[side]["1"][ref]
        actual = pad_angle(pin, x, y)
        if not hagalu and ref in {"SW1", "R2", "R3", "C3"}:
            # C42371121 and the selected 0201 MLCCs/resistors have pad 1 left of pad 2 at JLC zero.
            pin2, = copper[side]["2"][ref]
            midpoint = tuple((a+b)/2 for a,b in zip(pin,pin2))
            if math.dist(midpoint, (x,y)) > .01:
                raise ValueError(f"{board.stem}: {ref} JLC placement origin differs from the physical pad center")
            jlc_rot = pad_angle(pin2, *pin) % 360
        else:
            difference = (actual - jlc_rot - reference[ref][1] + 180) % 360 - 180
            if abs(difference) > 2:  # the archived CPL has 0.01 mm resolution
                raise ValueError(f"{board.stem} {ref}: pad 1 differs from pilot convention by {difference:.2f}°")
        placement.append((ref, f"{x:.6f}", f"{y:.6f}", f"{jlc_rot:.2f}", side.title()))
        witness.append((ref, side.title(), f"{pin[0]:.6f}", f"{pin[1]:.6f}", f"{actual:.2f}"))
    write_csv(output / "BOM.csv", ("Comment", "Designator", "Footprint", "JLCPCB Part #"),
              [(value, ",".join(refs), pkg, code) for (value, pkg, code), refs in sorted(groups.items())])
    write_csv(output / "CPL.csv", ("Designator", "Mid X", "Mid Y", "Rotation", "Layer"), placement)
    write_csv(output / "pin1-check.csv", ("Designator", "Placement side", "Pad 1/A1 X mm (top coordinates)",
              "Pad 1/A1 Y mm (top coordinates)", "Pad 1/A1 direction, placement side, degrees CCW from right"), witness)
    return {side: sum(row[-1] == side for row in placement) for side in ("Top", "Bottom")}


def archive_files(path, entries):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for entry in sorted(entries):
            z.write(entry, entry.name)
    with zipfile.ZipFile(path) as z:
        if z.testzip():
            raise ValueError(f"{path}: archive CRC failure")


def hagalu_outline(board_text, cut):
    coordinate = r"([\d.-]+)"
    pattern = (rf'\(gr_line\s+\(start {coordinate} {coordinate}\)\s+\(end {coordinate} {coordinate}\)'
               r'.*?\(layer "([^"]+)"\)')
    edges = [tuple(map(float, (x1,y1,x2,y2))) for x1,y1,x2,y2,layer in re.findall(pattern, board_text, re.S)
             if layer == "Edge.Cuts"]
    walls = sorted(x1 for x1,y1,x2,y2 in edges if x1 == x2 and min(y1,y2)<cut<max(y1,y2))
    if len(walls) != 2 or abs(walls[1]-walls[0]-2.50) > .002:
        raise ValueError("Hagalu cut mark must cross its 2.50 mm narrow neck")
    top = min(y for _,y,_,_ in edges)
    top_wall, = [(x1,x2) for x1,y1,x2,y2 in edges if y1 == top and y2 == top]
    return top, abs(top_wall[1] - top_wall[0])


def make_package(form, stem, work):
    source = HERE / form
    project = work / "project"
    shutil.copytree(source, project, ignore=shutil.ignore_patterns("*.lck", "*.kicad_prl", ".history", "*-backups", ".DS_Store"))
    board = project / (stem + ".kicad_pcb")
    sources = {f.name: digest(f) for f in project.glob(stem + ".kicad_*")}
    board_text = board.read_text()
    markers = re.findall(r'\(gr_text\s+"([^"]+)"\s+\(at\s+[-\d.]+\s+([-\d.]+)', board_text)
    cuts = [float(y) for label, y in markers if label.startswith("TAIL CUT")]
    if len(cuts) != 1:
        raise ValueError(f"{form}: missing or incorrect cut through the neck")
    geometry = {"tail_cut_board_y_mm": cuts[0]}
    if form.startswith("hagalu"):
        top, width = hagalu_outline(board_text, cuts[0])
        marks = {label: float(y) for label, y in markers}
        start = marks["BEND START" if form == "hagalu-fold" else "KEEP FLAT"]
        end = marks["BEND END"]
        band = round(end - start, 3)
        if band != (1.80 if form == "hagalu-fold" else .55) or abs(width-6.4) > .002:
            raise ValueError(f"{form}: unexpected marked bay spacing ({band:.3f} mm)")
        geometry.update({"bay_spacing_mm": band, "radio_bay_to_cut_mm": round(cuts[0] - end, 3),
                         "collector_length_mm": round(start - top, 3), "retained_width_mm": round(width, 3),
                         "retained_length_mm": round(cuts[0] - top, 3)})
    output = work / "handoff"
    output.mkdir()
    gerber = work / "gerber"
    gerber.mkdir()
    run("pcb", "export", "gerbers", "--use-drill-file-origin", "--layers", LAYERS, "-o", gerber, board)
    if {path.suffix for path in gerber.iterdir()} != EXTENSIONS:
        raise ValueError(f"{stem}: incomplete or unexpected Gerber layer set")
    job = json.loads((gerber / (stem + "-job.gbrjob")).read_text())
    stack = job["MaterialStackup"]
    dielectrics = [layer.get("Material") for layer in stack if layer["Type"] == "Dielectric"]
    if job["GeneralSpecs"]["LayerNumber"] != 2 or dielectrics != ["Polyimide"]:
        raise ValueError(f"{stem}: Gerber job does not describe two-layer PI flex")
    if form == "hagalu-fold":
        geometry.update({"target_bonded_face_gap_max_mm": .10,
                         "form_axis_y_mm": marks["FORM AXIS"],
                         "ideal_flat_fold_length_mm": round(max(marks["FORM AXIS"] - top, cuts[0] - marks["FORM AXIS"]), 3),
                         "forming_status": "One-time bonded crease requires fabricator approval and a formed coupon"})
    run("pcb", "export", "drill", "--format", "excellon", "--excellon-units", "mm",
        "--drill-origin", "plot", "--excellon-separate-th", "-o", gerber, board)
    pth = (gerber / (stem + "-PTH.drl")).read_text()
    holes = plated_drills(pth)
    if "METRIC" not in pth or not holes:
        raise ValueError(f"{stem}: plated drill hits absent")
    copper = {}
    for side, ext in (("top", ".gtl"), ("bottom", ".gbl")):
        layer, = gerber.glob("*" + ext)
        data = layer.read_text()
        check_drill_alignment(data, holes)
        copper[side] = {number: plated_pins(data, number) for number in ("1", "2", "3", "4", "A1", "A2", "B1", "B2", "C1", "C2", "D1", "D2")}
        if form.startswith("hagalu") and side == "top":
            nets = component_nets(data, "U2")
            if (set(nets) != {"1", "2", "3", "4", "5"} or nets["1"] != "RST"
                    or not nets["2"].startswith("unconnected-") or nets["3"] != "GND"
                    or nets["4"] != "VCC" or nets["5"] != "GND"):
                raise ValueError(f"{form}: U2 copper differs from the original S6 DQN pin map: {nets}")
        antenna_side = "top" if form == "irulu" else "bottom"
        mask_ext, paste_ext = (".gts", ".gtp") if side == "top" else (".gbs", ".gbp")
        mask = next(gerber.glob("*" + mask_ext)).read_text()
        paste = next(gerber.glob("*" + paste_ext)).read_text()
        if side == "bottom":
            require_empty_bottom_paste(paste)
            check_bottom_coverlay(mask, copper[side], form)
        debug = ["TP1", "TP2"] if form == "irulu" else ["TP1", "TP2", "TP3", "TP4"]
        if (component_nets(data, "J1") != {"1": "GND", "2": "TXD", "3": "RXD", "4": "VCC"}
                or "%TO.C,J1*%" not in mask or "%TO.C,J1*%" in paste):
            raise ValueError(f"{form}: J1 wiring or bare plated holes differ from the programming jig")
        for ref in debug:
            if (f"%TO.C,{ref}*%" in mask) != (side == "top") or f"%TO.C,{ref}*%" in paste:
                raise ValueError(f"{form}: {ref} must be an exposed top-only, paste-free probe")
        for ref, net in (("AE1", "RF"), ("AE2", "GND")):
            exposed = f"%TO.C,{ref}*%" in mask
            want = side == antenna_side
            if component_nets(data, ref) != ({"1": net} if want else {}) or exposed != want:
                raise ValueError(f"{form}: {ref} copper/coverlay disagree with {antenna_side} {net} land")
            if f"%TO.C,{ref}*%" in paste:
                raise ValueError(f"{form}: {ref} hand-bond land has paste on {side}")
    if form.startswith("hagalu") and not {"TP1", "TP2", "TP3", "TP4"} <= set(copper["top"]["1"]):
        raise ValueError(f"{form}: missing one of the four physical debug lands on the front")
    archive_files(output / "Gerbers-and-drill.zip", gerber.iterdir())
    counts = write_assembly(board, work, output, copper, pilot_reference("V1" if form == "irulu" else "S6"))
    # Keep mechanical marks and fabrication notes out of the laser outline.
    drawing = output / "mechanical-reference.svg"
    drawing_layers = "Edge.Cuts,Dwgs.User,Cmts.User"
    if form == "irulu":
        drawing_layers += ",B.Fab"
    run("pcb", "export", "svg", "--mode-single", "--page-size-mode", "2", "--exclude-drawing-sheet",
        "--black-and-white", "--layers", drawing_layers, "-o", drawing, board)
    # KiCad 10.0.7 emits the default SVG namespace twice on some platforms.
    namespace = '  xmlns="http://www.w3.org/2000/svg"\n'
    svg = drawing.read_text().replace(namespace * 2, namespace, 1)
    ElementTree.fromstring(svg)
    drawing.write_text(svg)
    run("sch", "erc", "--severity-all", "--format", "json", "-o", output / "ERC.json", board.with_suffix(".kicad_sch"))
    run("pcb", "drc", "--severity-all", "--schematic-parity", "--format", "json", "-o", output / "DRC.json", board)
    erc, drc = (json.loads((output / f).read_text()) for f in ("ERC.json", "DRC.json"))
    findings = {"erc": sum(len(s["violations"]) for s in erc["sheets"]),
                **{k: len(drc[k]) for k in ("violations", "unconnected_items", "schematic_parity")}}
    shutil.copyfile(HERE / "manufacturing.md", output / "READ-ME-FIRST.md")
    guide = source / "battery-mount.svg" if form == "irulu" else HERE / "hagalu-assembly.svg"
    if form.startswith("hagalu"):
        meta = ElementTree.parse(guide).find("{http://www.w3.org/2000/svg}metadata[@id='source-boards']")
        if meta is None or json.loads(meta.text).get(form) != sources[board.name]:
            raise ValueError("Hagalu assembly drawing is stale. Regenerate with draw-hagalu.py.")
    else:
        meta = ElementTree.parse(guide).find("{http://www.w3.org/2000/svg}metadata[@id='source-board']")
        if meta is None or meta.text != sources[board.name]:
            raise ValueError("Irulu battery drawing is stale. Regenerate it with irulu/refresh-mount.py.")
    shutil.copyfile(guide, output / guide.name)
    manifest = {"status": "PRE-CAM engineering review", "form": form, "source_sha256": sources,
                "kicad_version": run("version"), "gerber_stack_thickness_mm": job["GeneralSpecs"]["BoardThickness"],
                "drawing_geometry": geometry,
                "plated_drill_hits": len(holes), "programming_holes": 4, "programming_drill_mm": .8,
                "baseline_placements": counts, "reported_findings": findings,
                "files_sha256": {f.name: digest(f) for f in sorted(output.iterdir())}}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    result = work / (form + "-pre-cam.zip")
    archive_files(result, output.iterdir())
    if any(digest(source / name) != value for name, value in sources.items()):
        raise RuntimeError(f"{form} source changed during export, rerun from the saved revision")
    print(f"{form}: {counts}, {findings}")
    return result, any(findings.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "review", help="output directory")
    parser.add_argument("--form", choices=PROJECTS, help="generate one form (default: all three)")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    # Construct and verify every archive before replacing the last set.
    with tempfile.TemporaryDirectory(dir=args.output) as tmp:
        results = []
        for form in ([args.form] if args.form else PROJECTS):
            stem = PROJECTS[form]
            work = Path(tmp) / form
            work.mkdir()
            results.append(make_package(form, stem, work))
        failed = [path for path, has_findings in results if has_findings]
        if failed:
            diagnostics = Path(tempfile.mkdtemp(prefix="failed-review-", dir=args.output))
            for path in failed:
                os.replace(path, diagnostics / path.name)
            print(f"Design checks reported findings. Diagnostic packages written to {diagnostics}.",
                  file=sys.stderr)
            return 1
        for result, _ in results:
            os.replace(result, args.output / result.name)
        return 0


if __name__ == "__main__":
    sys.exit(main())
