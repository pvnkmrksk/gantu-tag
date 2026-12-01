#!/usr/bin/env python3
"""Verify the three saved flex designs with KiCad 10 and its pcbnew Python."""
import argparse
from collections import Counter
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import pcbnew as k


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BOARDS = {
    "fold": HERE / "hagalu-fold/hagalu_fold.kicad_pcb",
    "straight": HERE / "hagalu-straight/hagalu_straight.kicad_pcb",
    "irulu": HERE / "irulu/irulu_337_flex.kicad_pcb",
}
HAGALU_SPACING = {"fold": 1.80, "straight": .55}
HAGALU_WAIST = 1.20
DIODES = {f"PD{i}" for i in range(1, 7)}
DEBUG_PADS = {
    "hagalu": {"TP1": "/EN", "TP2": "/ADC1", "TP3": "/RST", "TP4": "/GPIO2"},
    "irulu": {"TP1": "/GPIO2", "TP2": "/EN"},
}
CLI = os.getenv("KICAD_CLI") or shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def xy(position):
    return k.ToMM(position.x), k.ToMM(position.y)


def body_outline(board):
    polygons = k.SHAPE_POLY_SET()
    require(board.GetBoardPolygonOutlines(polygons, False) and polygons.OutlineCount() == 1,
            "Expected one closed exterior outline")
    ring = polygons.COutline(0)
    return [xy(ring.CPoint(i)) for i in range(ring.PointCount())]


def drawing_y(board, *labels):
    matches = [k.ToMM(d.GetY()) for d in board.GetDrawings()
               if isinstance(d, k.PCB_TEXT) and d.GetLayer() == k.Dwgs_User and d.GetText() in labels]
    require(len(matches) == 1, f"Expected one drawing mark from {labels}, found {len(matches)}")
    return matches[0]


def trim_y(board, form):
    marks = [d.GetText() for d in board.GetDrawings() if isinstance(d, k.PCB_TEXT)
             and d.GetLayer() == k.Dwgs_User and d.GetText().startswith("TAIL CUT")]
    require(len(marks) == 1, f"{form} needs one physical trim mark")
    return drawing_y(board, marks[0])


def hagalu_bend(board, form):
    start = drawing_y(board, "BEND START") if form == "fold" else drawing_y(board, "KEEP FLAT", "BEND START")
    end = drawing_y(board, "BEND END")
    require(abs(end-start-HAGALU_SPACING[form]) < .002, f"{form} bend spacing is {end-start:.3f} mm")
    return start, end


def constant_strip(outline, y_min, y_max, width):
    """Check both physical edges at every change of the outline in this interval."""
    levels = sorted({y_min, y_max, *(y for _, y in outline if y_min < y < y_max)})
    segments = list(zip(outline, outline[1:] + outline[:1]))
    for low, high in zip(levels, levels[1:]):
        y = (low+high)/2
        walls = [(x1,x2) for (x1,y1),(x2,y2) in segments if min(y1,y2) < y < max(y1,y2)]
        require(len(walls) == 2 and all(x1 == x2 for x1,x2 in walls)
                and abs(abs(walls[1][0]-walls[0][0])-width) < .002,
                f"Expected {width:.2f} mm parallel strip at Y {y:.3f}, got wall endpoints {walls}")


def project_check(filename):
    path = ROOT / "v9" / filename
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def electrical_reference(board, form, cut):
    battery = form == "irulu"
    refdir = ROOT / ("irulu" if battery else "hagalu")
    pilot = k.LoadBoard(str(refdir / ("insect_tag_v8_battery.kicad_pcb" if battery
                                     else "insect_tag_v8_solar.kicad_pcb")))
    active = {"U1", "Y1", "C1", "C4", "J1", "AE1", "AE2"}
    active.update({"R1", "C2", "BT1"} if battery else DIODES | {"U2", "R2", "D2", "C5"})
    debug = DEBUG_PADS["irulu" if battery else "hagalu"]
    motion = {"SW1", "R2", "R3", "C3"} if battery else set()
    expected = active | set(debug) | motion
    require({f.GetReference() for f in board.GetFootprints() if not f.GetReference().startswith("KT")} == expected,
            f"{form} footprint population differs from the reference and approved changes")
    fitted = [f for f in board.GetFootprints() if not f.IsExcludedFromBOM() and not f.IsDNP()]
    require(len(fitted) == (6 + len(motion) if battery else 14) and all(f.GetLayer() == k.F_Cu for f in fitted),
            f"{form} must fit all its components on the same front side")
    require(not any(p.IsOnLayer(k.B_Paste) for f in board.GetFootprints() for p in f.Pads())
            and not any(d.GetLayer() == k.B_Paste for f in board.GetFootprints() for d in f.GraphicalItems())
            and not any(d.GetLayer() == k.B_Paste for d in board.GetDrawings())
            and not any(k.B_Paste in z.GetLayerSet().Seq() for z in board.Zones()),
            f"{form} contains a bottom paste aperture")
    for ref in active:
        old = pilot.FindFootprintByReference(ref)
        new = board.FindFootprintByReference(ref)
        require(new is not None, f"{form} missing {ref}")
        if ref != "BT1":
            require(old.GetValue() == new.GetValue(), f"{form} {ref} value changed")
        nets = {p.GetNumber(): p.GetNetname() for p in old.Pads()}
        if ref == "U1":
            nets["10"] = "/GPIO2"
            if not battery:
                nets["5"] = "/ADC1"
        require({p.GetNumber(): p.GetNetname() for p in new.Pads()} == nets,
                f"{form} {ref} differs from the pilot pin map and approved debug connections")
    antenna_face = k.F_Mask if battery else k.B_Mask
    copper_face = k.F_Cu if battery else k.B_Cu
    for ref, net in (("AE1", "/RF"), ("AE2", "GND")):
        fp = board.FindFootprintByReference(ref)
        land = fp.FindPadByNumber("1")
        original = pilot.FindFootprintByReference(ref).FindPadByNumber("1")
        require(fp.IsExcludedFromBOM() and fp.IsExcludedFromPosFiles() and land.GetSize() == original.GetSize()
                and land.GetNetname() == net and set(land.GetLayerSet().Seq()) == {copper_face, antenna_face}
                and k.ToMM(land.GetBoundingBox().GetBottom()) < cut - .15,
                f"{form} {ref} must retain the pilot wire-land dimensions and a bare connection on {net}")
    for ref, net in debug.items():
        fp = board.FindFootprintByReference(ref)
        pad = fp.FindPadByNumber("1")
        require(fp.IsExcludedFromBOM() and fp.IsExcludedFromPosFiles() and pad.GetNetname() == net
                and set(pad.GetLayerSet().Seq()) == {k.F_Cu, k.F_Mask}
                and xy(pad.GetSize()) == (.65, .65) and xy(pad.GetDrillSize()) == (0, 0),
                f"{form} {ref} must be an undrilled 0.65 mm top probe on {net}")
    header = board.FindFootprintByReference("J1")
    old_header = pilot.FindFootprintByReference("J1")
    require(header.IsExcludedFromBOM() and header.IsExcludedFromPosFiles(), f"{form} J1 is a bare header")
    for pad in header.Pads():
        old = old_header.FindPadByNumber(pad.GetNumber())
        require(pad.GetPosition()-header.GetPosition() == old.GetPosition()-old_header.GetPosition()
                and xy(pad.GetDrillSize()) == (.80, .80) and xy(pad.GetSize()) == (1.60, 1.60)
                and pad.GetShape() == old.GetShape() and pad.GetAttribute() == k.PAD_ATTRIB_PTH
                and pad.IsOnLayer(k.F_Mask) and pad.IsOnLayer(k.B_Mask)
                and not pad.IsOnLayer(k.F_Paste) and not pad.IsOnLayer(k.B_Paste),
                f"{form} J1.{pad.GetNumber()} does not match the existing 2.54 mm programming jig")
    if not battery:
        supervisor = board.FindFootprintByReference("U2")
        require(supervisor.GetFPIDAsString() == pilot.FindFootprintByReference("U2").GetFPIDAsString()
                and supervisor.GetValue() == "TPS3831G18DQNR", f"{form} requires the 1 × 1 mm S6 supervisor")
    else:
        expected_pins = {
            "SW1": {"1": "VCC", "2": "/SW_RAW"},
            "R2": {"1": "/GPIO2", "2": "GND"},
            "R3": {"1": "/SW_RAW", "2": "/GPIO2"},
            "C3": {"1": "/GPIO2", "2": "GND"},
        }
        for ref, pins in expected_pins.items():
            physical = {p.GetNumber(): p.GetNetname() for p in board.FindFootprintByReference(ref).Pads()}
            require(physical == pins, f"Irulu edge-counter pin map differs at {ref}: {physical}")


def mechanical(board, form, cut):
    start, end = hagalu_bend(board, form)
    outline = body_outline(board)
    top = min(y for _,y in outline)
    width = 6.40
    constant_strip(outline, cut-.15, cut+.15, 2.5)
    retained = [x for x,y in outline if y <= cut]
    require(max(retained)-min(retained) <= width + .002, f"{form} exceeds the pilot width")
    constant_strip(outline, start, end, HAGALU_WAIST)
    def clear(top, bottom):
        return bottom <= start or top >= end

    footprints = list(board.GetFootprints())
    bank = [f for f in footprints if f.GetReference() in DIODES]
    centers = {(f.GetX(), f.GetY()) for f in bank}
    columns = {x for x, _ in centers}
    rows = {y for _, y in centers}
    require(len(columns) == 2 and len(rows) == 3 and len(centers) == 6
            and len({f.GetOrientationDegrees() % 180 for f in bank}) == 1,
            f"{form} needs two aligned columns and three complete rows of parallel photodiodes")
    require({f.GetReference() for f in footprints if k.ToMM(f.GetY()) < start} == DIODES
            and all(f.GetLayer() == k.F_Cu for f in bank), f"{form} optical bay must contain only the six diodes")
    supervisor = board.FindFootprintByReference("U2")
    require(end < k.ToMM(supervisor.GetY()) < cut and supervisor.GetLayer() == k.F_Cu,
            f"{form} supervisor must be on the front of the electronics bay")
    for f in footprints:
        courtyard = f.GetCourtyard(k.F_CrtYd if f.GetLayer() == k.F_Cu else k.B_CrtYd)
        if courtyard.OutlineCount():
            box = courtyard.BBox()
            require(clear(k.ToMM(box.GetTop()), k.ToMM(box.GetBottom())),
                    f"{form} {f.GetReference()} courtyard crosses into the bend")
        for p in f.Pads():
            box = p.GetBoundingBox()
            require(clear(k.ToMM(box.GetTop()), k.ToMM(box.GetBottom())), f"{form} land touches bend")
            if k.ToMM(box.GetTop()) < cut and p.IsOnLayer(k.B_Mask):
                require(f.GetReference() in {"AE1", "AE2"} and k.ToMM(box.GetTop()) > end,
                        f"{form} unexpected exposed inward-facing land on {f.GetReference()}")
    crossings = []
    for t in board.GetTracks():
        if isinstance(t, k.PCB_VIA):
            r = k.ToMM(t.GetWidth(k.F_Cu)) / 2
            y = xy(t.GetPosition())[1]
            require(clear(y-r, y+r), f"{form} via in bend")
            if y < cut:
                require(t.IsTented(False), f"{form} inward-facing via exposed")
            continue
        (x1, y1), (x2, y2) = xy(t.GetStart()), xy(t.GetEnd())
        low, high = sorted((y1, y2))
        r = k.ToMM(t.GetWidth()) / 2
        if not clear(low-r, high+r):
            require(low < start < end < high and x1 == x2 and t.GetLayer() == k.B_Cu,
                    f"{form} needs complete, straight crease crossings on the compressive face")
            crossings.append(t.GetNetname())
    require(sorted(crossings) == ["GND", "VCC"], f"{form} bend nets {crossings}")
    for z in board.Zones():
        box = z.GetBoundingBox()
        require(clear(k.ToMM(box.GetTop()), k.ToMM(box.GetBottom())), f"{form} zone in bend")
    if form == "fold":
        axis = drawing_y(board, "FORM AXIS")
        tip_inset = (cut-axis) - (axis-top)
        require(start < axis < end and 0 <= tip_inset <= 1.0,
                f"Flat fold must put the collector within 1 mm of the radio end; inset {tip_inset:.2f} mm")
    print(f"{form}: {width:.2f} × {cut-top:.2f} mm flat body, "
          f"{HAGALU_WAIST:.2f} × {end-start:.2f} mm two-trace neck between the shoulders")


def check_irulu_pilot(board):
    pilot = k.LoadBoard(str(ROOT / "irulu/insect_tag_v8_battery.kicad_pcb"))
    for ref in ("U1", "Y1", "C1", "C2", "C4", "R1", "AE1", "AE2", "J1"):
        old, new = [b.FindFootprintByReference(ref) for b in (pilot, board)]
        require(old.GetPosition() == new.GetPosition() and old.GetOrientationDegrees() == new.GetOrientationDegrees()
                and old.GetLayer() == new.GetLayer() and old.GetFPIDAsString() == new.GetFPIDAsString(),
                f"Irulu {ref} moved or changed footprint from the fabricated board")
        def lands(fp):
            return Counter((p.GetNumber(), xy(p.GetPosition()), xy(p.GetSize()), p.GetShape(),
                            xy(p.GetDrillSize())) for p in fp.Pads())
        require(lands(old) == lands(new), f"Irulu {ref} no longer matches the pilot lands")

    def radio_tracks(b):
        return Counter((t.GetNetname(), t.GetLayerName(), t.GetWidth(),
                        tuple(sorted((xy(t.GetStart()), xy(t.GetEnd())))))
                       for t in b.GetTracks() if t.GetNetname() in {"/RF", "/XO_P", "/XO_N"})
    require(radio_tracks(pilot) == radio_tracks(board), "Irulu RF or crystal routing differs from the pilot")

    # Compare the full pilot perimeter outside the switch shoulder and removable head.
    # The pilot's original polygonal circle is offset by 30 µm for JLC copper clearance.
    limit = k.SHAPE_POLY_SET()
    limit.NewOutline()
    for x, y in ((90, 90), (110, 90), (110, 104.05), (102.581, 104.05),
                 (102.581, 102.64), (97.419, 102.64), (97.419, 104.05), (90, 104.05)):
        limit.Append(k.VECTOR2I(k.FromMM(x), k.FromMM(y)))
    bodies = []
    for b in (pilot, board):
        shape = k.SHAPE_POLY_SET()
        require(b.GetBoardPolygonOutlines(shape, False), "Cannot read Irulu outline")
        bodies.append(shape)
    inside = k.SHAPE_POLY_SET(bodies[0])
    inside.BooleanSubtract(bodies[1])
    inside.BooleanIntersection(limit)
    require(inside.Area() == 0, "Irulu cuts into the fabricated circular body")
    envelope = k.SHAPE_POLY_SET(bodies[0])
    envelope.Inflate(k.FromMM(.032), k.CORNER_STRATEGY_ROUND_ALL_CORNERS, k.FromMM(.0005))
    bodies[1].BooleanSubtract(envelope)
    bodies[1].BooleanIntersection(limit)
    require(bodies[1].Area() == 0, "Irulu circular perimeter moved beyond its 0.03 mm flex allowance")


def round_irulu(board, cut):
    # Compare the finished tag, including its residual neck, with the pilot drawing.
    # The programming head widens beyond the cut and is discarded.
    outline = body_outline(board)
    retained = []
    for (x1, y1), (x2, y2) in zip(outline[-1:] + outline[:-1], outline):
        if (y1 < cut) != (y2 < cut):
            retained.append((x1 + (x2-x1) * (cut-y1) / (y2-y1), cut))
        if y2 < cut:
            retained.append((x2, y2))
    xs, ys = zip(*retained)
    width, height = max(xs)-min(xs), max(ys)-min(ys)
    edges = list(zip(retained, retained[1:] + retained[:1]))
    area = abs(sum(a[0]*b[1] - a[1]*b[0] for a, b in edges)) / 2
    require(abs(width - 7.26) < .003, f"Irulu concentric flex diameter changed to {width:.2f} mm")
    require(all(abs(x - 100) <= 2.581 for x, y in retained if y >= 102.64),
            "Irulu motion shoulder extends beyond the 5.16 mm envelope")
    check_irulu_pilot(board)
    constant_strip(outline, cut-.15, cut+.15, 1.80)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if k.ToMM(pad.GetY()) < cut and pad.IsOnLayer(k.B_Mask):
                require(fp.GetReference() == "BT1" and pad.GetNetname() == "GND",
                        f"Irulu exposed underside at {fp.GetReference()}.{pad.GetNumber()}")
    for via in (t for t in board.GetTracks() if isinstance(t, k.PCB_VIA)):
        if k.ToMM(via.GetY()) < cut:
            require(via.IsTented(False), "Irulu underside via exposed near the cell")
    print(f"Irulu: {width:.2f} × {height:.2f} mm after trimming, {area:.2f} mm², 1.80 mm cut neck")


def layout_signature(board, start, fold_start):
    # Translate only the harvesting bay onto the fold coordinates. The radio,
    # debug tail, RF launch and both endpoints of every bend trace must match.
    shift = start - fold_start
    def point(vector):
        x, y = xy(vector)
        return round(x, 6), round(y - shift if y <= start else y, 6)
    def canonical_ring(points):
        """The same closed contour can start at any vertex and wind either way."""
        forward = tuple(points)
        reverse = forward[::-1]
        first = min(forward)
        return min(ring[i:] + ring[:i] for ring in (forward, reverse)
                   for i, vertex in enumerate(ring) if vertex == first)
    signature = Counter()
    outlines = k.SHAPE_POLY_SET()
    require(board.GetBoardPolygonOutlines(outlines, False) and outlines.OutlineCount() == 1,
            "Invalid Hagalu exterior")
    outline = outlines.COutline(0)
    signature["outline", canonical_ring(point(outline.CPoint(i)) for i in range(outline.PointCount()))] += 1
    for f in board.GetFootprints():
        signature["part", f.GetReference(), f.GetValue(), str(f.GetFPIDAsString()),
                  f.GetLayer(), f.GetOrientationDegrees(), point(f.GetPosition())] += 1
        for p in f.Pads():
            signature["pad", f.GetReference(), p.GetNumber(), p.GetNetname(),
                      tuple(p.GetLayerSet().Seq()), point(p.GetPosition()), xy(p.GetSize()),
                      p.GetShape(), p.GetOrientationDegrees(), p.GetRoundRectRadiusRatio(),
                      p.GetSolderMaskExpansion(k.F_Mask), p.GetSolderMaskExpansion(k.B_Mask)] += 1
    for t in board.GetTracks():
        if isinstance(t, k.PCB_VIA):
            signature["via", t.GetNetname(), point(t.GetPosition()), t.GetDrillValue(),
                      t.GetWidth(k.F_Cu), t.IsTented(False), t.IsTented(True)] += 1
        else:
            require(not isinstance(t, k.PCB_ARC), "Extend geometry comparison for curved traces")
            endpoints = tuple(sorted((point(t.GetStart()), point(t.GetEnd()))))
            signature["trace", t.GetNetname(), t.GetLayer(), t.GetWidth(), endpoints] += 1
    return signature


def ground_regions(board, start, fold_start):
    regions = {}
    for zone in board.Zones():
        collector = k.ToMM(zone.GetBoundingBox().GetBottom()) <= start
        for layer in zone.GetLayerSet().Seq():
            for kind, shape in (("boundary", zone.Outline()), ("fill", zone.GetFilledPolysList(layer))):
                key = zone.GetZoneName(), zone.GetNetname(), layer, kind
                require(key not in regions, f"Ambiguous copper zone {key}")
                region = k.SHAPE_POLY_SET(shape)
                if collector:
                    region.Move(k.VECTOR2I(0, k.FromMM(fold_start-start)))
                regions[key] = region
    return regions


def check_project(form, reports):
    boardpath = BOARDS[form]
    for job, ext, flags in (("erc", "kicad_sch", []),
                            ("drc", "kicad_pcb", ["--refill-zones", "--schematic-parity"])):
        report = reports / f"{form}-{job}.json"
        result = subprocess.run([CLI, "sch" if job == "erc" else "pcb", job, "--format", "json",
                                 "--severity-all", "--exit-code-violations", *flags, "-o", str(report),
                                 str(boardpath.with_suffix("." + ext))], capture_output=True, text=True)
        if result.returncode == 5 and report.is_file():
            data = json.loads(report.read_text())
            findings = [item for group in ("violations", "unconnected_items", "schematic_parity")
                        for item in data.get(group, [])]
            for sheet in data.get("sheets", []):
                findings.extend(sheet["violations"])
            for item in findings:
                parts = ", ".join(f"{p['description']} at {p.get('pos', {})}" for p in item.get("items", []))
                print(f"{form} {job.upper()}: {item['description']}  {parts}", file=sys.stderr)
        elif result.returncode:
            print(result.stderr or result.stdout, file=sys.stderr)
        result.check_returncode()
    board = k.LoadBoard(str(boardpath))
    cut = trim_y(board, form)
    electrical_reference(board, form, cut)
    require(board.GetDesignSettings().GetBoardThickness() == k.FromMM(.116), f"{form} stack thickness")
    for via in (t for t in board.GetTracks() if isinstance(t, k.PCB_VIA)):
        require(via.GetWidth(k.F_Cu)-via.GetDrillValue() >= k.FromMM(.20), f"{form} undersized annulus")
    if form != "irulu":
        mechanical(board, form, cut)
    else:
        round_irulu(board, cut)
        project_check("check-mechanics.py").check_cell(boardpath, flex_coverlay=True)
    removed = {f.GetReference() for f in board.GetFootprints() if xy(f.GetPosition())[1] >= cut}
    tail_refs = {ref for ref in removed if not ref.startswith("KT")}
    debug = DEBUG_PADS["irulu" if form == "irulu" else "hagalu"]
    require(tail_refs == {"J1", *debug}, f"{form} unexpected tail population {sorted(tail_refs)}")
    on_tail = {p.GetNetname() for ref in tail_refs for p in board.FindFootprintByReference(ref).Pads()}
    through_neck = set()
    for t in board.GetTracks():
        if not isinstance(t, k.PCB_VIA):
            low, high = sorted((xy(t.GetStart())[1], xy(t.GetEnd())[1]))
            if low <= cut < high:
                through_neck.add(t.GetNetname())
    require(through_neck == on_tail, f"{form} neck contains {sorted(through_neck)}, expected {sorted(on_tail)}")
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            bounds = pad.GetBoundingBox()
            if fp.GetReference() in tail_refs:
                require(k.ToMM(bounds.GetTop()) > cut+.15, f"{form} cut clips {fp.GetReference()}")
            else:
                require(k.ToMM(bounds.GetBottom()) < cut-.15, f"{form} cut clips {fp.GetReference()}")
    tail = project_check("check-tail.py")
    with tempfile.TemporaryDirectory() as temp:
        for offset in (-.15, 0., .15):
            trial = round(cut + offset, 3)
            require(tail.check_tail(boardpath, trial, removed, CLI, Path(temp)/str(trial),
                                    pilot_irulu_planes=(form == "irulu")),
                    f"{form} cut at {trial:.2f} mm opens a retained connection")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path)
    parser.add_argument("--board", choices=BOARDS)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as default:
        reports = args.reports or Path(default)
        reports.mkdir(parents=True, exist_ok=True)
        if args.board:
            check_project(args.board, reports)
            return
        for form in BOARDS:
            subprocess.run([sys.executable, __file__, "--board", form, "--reports", str(reports)], check=True)
        fold, straight = [k.LoadBoard(str(BOARDS[form])) for form in ("fold", "straight")]
        fold_start, fold_end = hagalu_bend(fold, "fold")
        straight_start, straight_end = hagalu_bend(straight, "straight")
        require(fold_end == straight_end and trim_y(fold, "fold") == trim_y(straight, "straight"),
                "Hagalu radio-bay boundary or trim coordinates differ")
        a = layout_signature(fold, fold_start, fold_start)
        b = layout_signature(straight, straight_start, fold_start)
        require(a == b, f"Hagalu geometry mismatch: {list((a-b).keys())[:2]} / {list((b-a).keys())[:2]}")
        a = ground_regions(fold, fold_start, fold_start)
        b = ground_regions(straight, straight_start, fold_start)
        require(a.keys() == b.keys(), "Hagalu zone names, layers or nets differ")
        for key, region in a.items():
            # A straight polygon edge can be split at different collinear vertices.
            # Compare the copper itself at native nanometre coordinates.
            region.BooleanXor(b[key])
            require(region.OutlineCount() == 0, f"Hagalu copper region differs at {key}")
        print("Both Hagalu placements, pad nets, tracks, vias and filled RF returns match after translation.")


if __name__ == "__main__":
    main()
