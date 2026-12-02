#!/usr/bin/env python3
"""Replot the saved panel, compare the released ZIP, and cross-check its assembly data and pad nets."""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import runpy
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
review = runpy.run_path(str(HERE.parent / "make-review.py"))
run_kicad = review["run"]
csv_rows = review["csv_rows"]
LAYERS = "F.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
DATE = re.compile(rb"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[+-]\d\d:\d\d|Z)?")
DATE_HEADERS = (b"%TF.CreationDate,", b"G04 Created by KiCad ", b"; DRILL file KiCad ",
                b"; #@! TF.CreationDate,", b'    "CreationDate": ')


def without_dates(data):
    return [DATE.sub(b"<timestamp>", line) if line.startswith(DATE_HEADERS) else line
            for line in data.splitlines()]


def compare_archive(board, archive, work):
    plots = work / "plots"
    run_kicad("pcb", "export", "gerbers", "--layers", LAYERS, "--use-drill-file-origin",
              "--subtract-soldermask", "-o", plots, board)
    run_kicad("pcb", "export", "drill", "--drill-origin", "plot", "--excellon-separate-th",
              "--generate-map", "--map-format", "gerberx2", "-o", str(plots) + "/", board)
    files = {path.name for path in plots.iterdir()}
    if len(archive.namelist()) != len(files) or set(archive.namelist()) != files:
        raise ValueError(f"ZIP member list differs from the export: {sorted(files ^ set(archive.namelist()))}. "
                         "Check also for duplicate members.")
    for name in sorted(files):
        if without_dates(archive.read(name)) != without_dates((plots / name).read_bytes()):
            raise ValueError(f"{name} differs from a fresh KiCad export")
    print(f"All {len(files)} archived files match fresh exports apart from creation timestamps.")


def pad_nets(archive):
    nets = defaultdict(set)
    for name in archive.namelist():
        if Path(name).suffix not in {".gtl", ".gbl"}:
            continue
        pad = net = None
        for line in archive.read(name).decode().splitlines():
            if line.startswith("%TO.P,"):
                pad = tuple(line[6:-2].split(",")[:2])
            elif line.startswith("%TO.N,"):
                net = line[6:-2]
            elif line == "%TD*%":
                pad = net = None
            elif line == "%TD.P*%":
                pad = None
            elif line == "%TD.N*%":
                net = None
            elif pad and net and (line.endswith("D03*") or line == "G36*"):
                nets[pad].add(net)
    return nets


def check_unit_nets(config, archive, work):
    nets = pad_nets(archive)
    expected_pads = set()
    part_codes = {}
    supervisors = []
    unit_count = 0
    for design, definition in config["designs"].items():
        source = (HERE / definition["pcb"]).with_suffix(".kicad_sch")
        netlist = work / f"{design}.xml"
        run_kicad("sch", "export", "netlist", "--format", "kicadxml", "-o", netlist, source)
        root = ElementTree.parse(netlist)
        expected = [(node.attrib["ref"], node.attrib["pin"], net.attrib["name"].lstrip("/"))
                    for net in root.findall("./nets/net") for node in net.findall("node")]
        parts = {comp.attrib["ref"]: comp.findtext("./fields/field[@name='LCSC']")
                 for comp in root.findall("./components/comp")}
        if not expected:
            raise ValueError(f"{source.name} exported an empty netlist")
        count = sum(row.count(design) for row in config["rows"])
        for index in range(1, count + 1):
            tag = f"{design}{index:02}"
            unit_count += 1
            for ref, pin, net in expected:
                pad = (f"{ref}_{tag}", pin)
                expected_pads.add(pad)
                if nets.get(pad) != {f"{tag}-{net}"}:
                    raise ValueError(f"{pad}: schematic expects {tag}-{net}, Gerber has {nets.get(pad)}")
            for ref, code in parts.items():
                if code:
                    part_codes[f"{ref}_{tag}"] = code
            if "U2" in parts:
                supervisors.append(f"U2_{tag}")
    extra = set(nets) - expected_pads
    if extra:
        raise ValueError(f"Copper has additional pad/net associations: {sorted(extra)}")
    if config.get("supervisor_split"):
        codes = [code for code, reel in config["supervisor_split"].items() for _ in range(reel["per_panel"])]
        if len(codes) != len(supervisors):
            raise ValueError("Supervisor reel allocation differs from schematic population")
        part_codes.update(zip(supervisors, codes))
    print(f"{len(expected_pads)} schematic pin/net entries match the copper attributes on {unit_count} units.")
    return part_codes


def check_assembly(board, fab, work, part_codes, cpl_offsets=None):
    cpl_offsets = cpl_offsets or {}
    positions = work / "positions.csv"
    run_kicad("pcb", "export", "pos", "--format", "csv", "--units", "mm",
              "--use-drill-file-origin", "--exclude-dnp", "-o", positions, board)
    bom = {}
    for row in csv_rows(fab / "BOM.csv"):
        for ref in row["Designator"].split(","):
            if ref in bom:
                raise ValueError(f"Duplicate BOM entry for {ref}")
            bom[ref] = row
    cpl_rows = csv_rows(fab / "CPL.csv")
    cpl = {row["Designator"]: row for row in cpl_rows}
    pos = csv_rows(positions)
    if set(cpl) != set(bom) or set(cpl) != {p["Ref"] for p in pos} or len(cpl_rows) != len(cpl):
        raise ValueError("Placement references differ between board, BOM and CPL or are duplicated")
    for p in pos:
        ref = p["Ref"]
        row = cpl[ref]
        for axis in ("X", "Y"):
            # KiCad rounds to six decimals and the assembly file rounds to three.
            if not math.isclose(float(p["Pos" + axis]), float(row["Mid " + axis]),
                                rel_tol=0, abs_tol=0.00050051):
                raise ValueError(f"{ref}: CPL {axis} differs from board origin/position")
        expected_rot = float(p["Rot"]) + float(cpl_offsets.get(bom[ref]["LCSC"], 0.0))
        error = (float(row["Rotation"]) - expected_rot + 180) % 360 - 180
        if not math.isclose(error, 0, abs_tol=0.050001) or row["Layer"] != "T" or p["Side"] != "top":
            raise ValueError(f"{ref}: placement rotation or assembly side differs")
        if (bom[ref]["Comment"], bom[ref]["Footprint"]) != (p["Val"], p["Package"]):
            raise ValueError(f"{ref}: BOM value or footprint differs from the board")
        if bom[ref]["LCSC"] != part_codes.get(ref):
            raise ValueError(f"{ref}: BOM part code differs from the schematic or configured reel allocation")
    print(f"{len(pos)} top placements agree with the BOM and CPL, including part codes and reel split.")


def main():
    config = json.loads((HERE / "panel.json").read_text())
    board = HERE / (config["name"] + ".kicad_pcb")
    fab = HERE / "fab" / board.stem
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, default=fab / (board.stem + "_gerbers.zip"),
                        help="Gerber ZIP to compare against the saved panel and its sibling assembly CSVs")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gantu-panel-check-") as temp, ZipFile(args.archive) as archive:
        work = Path(temp)
        compare_archive(board, archive, work)
        report = work / "drc.json"
        run_kicad("pcb", "drc", "--format", "json", "--severity-all", "--exit-code-violations",
                  "-o", report, board)
        data = json.loads(report.read_bytes())
        if data["violations"] or data["unconnected_items"]:
            raise ValueError("Panel DRC reported findings")
        print("Saved panel DRC: zero violations and zero unconnected items under the configured rules.")
        part_codes = check_unit_nets(config, archive, work)
        check_assembly(board, args.archive.parent, work, part_codes, config.get("cpl_rotation_offsets", {}))


if __name__ == "__main__":
    main()
