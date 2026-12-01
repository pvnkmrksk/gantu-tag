#!/usr/bin/env python3
"""Draw the saved Hagalu strip and its static fold with KiCad's pcbnew Python."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import pcbnew as k

import check


def draw(output, fold_path, straight_path):
    board = k.LoadBoard(str(fold_path))
    straight = k.LoadBoard(str(straight_path))
    outline = check.body_outline(board)
    cut = check.trim_y(board, "fold")
    start, end = check.hagalu_bend(board, "fold")
    straight_start, straight_end = check.hagalu_bend(straight, "straight")
    top = min(y for x, y in outline)
    left = min(x for x, y in outline if y == top)
    width = max(x for x, y in outline if y == top) - left
    thick = k.ToMM(board.GetDesignSettings().GetBoardThickness())
    band, bay = end - start, cut - end
    axis = check.drawing_y(board, "FORM AXIS")
    straight_len = check.trim_y(straight, "straight") - min(y for x, y in check.body_outline(straight))
    drawing = []

    def emit(markup):
        drawing.append(markup)

    def text(x, y, content, cls="note", anchor="start"):
        emit(f'<text x="{x:g}" y="{y:g}" class="{cls}" text-anchor="{anchor}">{content}</text>')

    def rect(x, y, w, h, fill, radius=0, stroke="none", pen=0):
        emit(f'<rect x="{x:.4f}" y="{y:.4f}" width="{w:.4f}" height="{h:.4f}" rx="{radius:g}"'
             f' fill="{fill}" stroke="{stroke}" stroke-width="{pen:g}"/>')

    def path(d, stroke, pen, fill="none", attrs=""):
        emit(f'<path d="{d}" stroke="{stroke}" stroke-width="{pen:g}" fill="{fill}" {attrs}/>')

    emit('<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="630" viewBox="0 0 1060 630"'
         ' role="img" aria-labelledby="title desc">')
    emit('<title id="title">Hagalu single-sided flex assembly</title>')
    hashes = {form: hashlib.sha256(path.read_bytes()).hexdigest()
              for form, path in (("hagalu-fold", fold_path), ("hagalu-straight", straight_path))}
    emit('<metadata id="source-boards">' + json.dumps(hashes, sort_keys=True) + '</metadata>')
    emit('<desc id="desc">Component-side flat view of the harvested-light tag and its removable programming tail. '
         'The radio bay folds behind the collector with backs facing and all components outside. Solid and dashed '
         'wire paths show opposite-side antenna exits, projected onto the front.</desc>')
    emit('<style>text{font-family:Inter,Arial,sans-serif;fill:#213a42}.title{font-size:30px;font-weight:650}'
         '.head{font-size:19px;font-weight:650}.label{font-size:15px;font-weight:600}.note{font-size:14px}'
         '.dim{font-size:13px;fill:#4d686b}.chip{font-size:.72px;fill:white;font-weight:600}</style>')
    rect(0, 0, 1060, 630, "#fbfcfa")
    text(32, 43, "Hagalu flex assembly", "title")
    text(32, 70, "The front carries all SMT. The two hand-bond antenna lands are exposed on the back of the radio bay.")
    path("M32 91H1028", "#bdcfc5", 1)
    text(32, 122, "Flat strip and removable tail", "head")
    text(512, 122, "Folded strip · side elevation", "head")

    # The component-side plan uses the actual board outline, pad coordinates and crossings.
    scale = 12.4
    xpos = lambda x: 73 + (x - left) * scale
    ypos = lambda y: 158 + (y - top) * scale
    pts = " ".join(f"{x:.4f},{y:.4f}" for x, y in outline)
    emit(f'<g transform="translate({xpos(0):.4f} {ypos(0):.4f}) scale({scale})">')
    emit(f'<defs><clipPath id="board"><polygon points="{pts}"/></clipPath></defs>')
    emit(f'<polygon points="{pts}" fill="#efdbaa" stroke="#826e3f" stroke-width=".105"/>')
    emit('<g clip-path="url(#board)">')
    rect(left, start, width, band, "#dcece3")
    rect(left - 2, cut, width + 4, max(y for x,y in outline) - cut, "#ece9da")
    for y in [start, end]:
        path(f"M{left:.4f} {y:.4f}h{width:.4f}", "#468576", .06, attrs='stroke-dasharray=".24 .2"')
    crossings = set()
    for track in board.GetTracks():
        if isinstance(track, k.PCB_VIA):
            continue
        (x1, y1), (_, y2) = check.xy(track.GetStart()), check.xy(track.GetEnd())
        if min(y1, y2) < start and max(y1, y2) > end:
            crossings.add(track.GetNetname().lstrip("/"))
            path(f"M{x1:.4f} {start:.4f}V{end:.4f}", "#b48648", k.ToMM(track.GetWidth()))
    emit('</g>')
    footprints = {f.GetReference(): f for f in board.GetFootprints()}
    # Package body sizes are nominal. Solder lands and contact locations come from KiCad.
    dims = {"U1": (3, 3), "U2": (1.0, 1.0), "Y1": (1.6, 1.2), "C1": (2, 1.25),
            "D2": (1.6, .8), "C5": (1, .5), "C4": (1, .5), "R2": (1, .5)}
    for ref, f in footprints.items():
        if ref.startswith("AE"):
            continue
        x, y = check.xy(f.GetPosition())
        tail_contact = ref.startswith(("J", "TP"))
        for pad in f.Pads():
            box = pad.GetBoundingBox()
            px, py = check.xy(box.GetOrigin())
            pw, ph = check.xy(box.GetSize())
            rect(px, py, pw, ph, "#bb975b" if tail_contact else "#b9b4a5",
                 min(pw, ph)/2 if tail_contact and pad.GetShape() == k.PAD_SHAPE_CIRCLE else .03)
            if ref == "J1":
                dx, dy = check.xy(pad.GetDrillSize())
                cx, cy = check.xy(pad.GetPosition())
                rect(cx-dx/2, cy-dy/2, dx, dy, "#fbfcfa", dx/2, "#816d48", .035)
        emit(f'<g transform="translate({x:.4f} {y:.4f}) rotate({-f.GetOrientationDegrees():g})">')
        if ref.startswith("PD"):
            rect(-1, -.625, 2, 1.25, "#344b5a", .09)
            rect(-.55, -.44, 1.10, .88, "#985a63", .06)
            path("M-.84 -.43v.86", "#eedcbd", .09)
        if ref in dims:
            w, h = dims[ref]
            fill = "#344b5a" if ref in ("U1", "U2", "D2", "R2") else ("#91a29b" if ref == "Y1" else "#b59b73")
            rect(-w/2, -h/2, w, h, fill, .07)
        emit('</g>')
        if ref in ("U1", "U2"):
            text(x, y+.23, ref, "chip", "middle")
    for ref, sign in (("AE1", 1), ("AE2", -1)):
        land = footprints[ref].FindPadByNumber("1")
        x, y = check.xy(land.GetPosition())
        edge = left + width if sign == 1 else left
        box = land.GetBoundingBox()
        rect(*check.xy(box.GetOrigin()), *check.xy(box.GetSize()), "none", .08, "#665b70", .12)
        dash = 'stroke-dasharray=".34 .20"' if ref == "AE2" else ""
        path(f"M{x:.4f} {y:.4f}H{edge:.4f}l{2*sign} -.65", "#895d3b", .19, attrs=dash)
        path(f"M{x+.15*sign:.4f} {y:.4f}H{edge:.4f}", "#427b70", .32, attrs=dash)
    # Collect the actual two vertical walls at the cut line.
    edges = list(zip(outline, outline[1:]+outline[:1]))
    neck_walls = sorted(x1 for (x1,y1),(x2,y2) in edges if x1 == x2 and min(y1,y2)<cut<max(y1,y2))
    assert len(neck_walls) == 2
    neck = neck_walls[1]-neck_walls[0]
    path(f"M{neck_walls[0]-.55:.4f} {cut:.4f}H{neck_walls[1]+.55:.4f}", "#a74e49", .16,
         attrs='stroke-dasharray=".31 .18"')
    emit('</g>')
    for by, ly in [(top+2.1,192), ((start+end)/2,251), (end+1.75,301), (cut,398), (cut+5.4,470)]:
        path(f"M176 {ypos(by):.2f}H189L200 {ly}H210", "#829490", 1.1)
    text(221, 181, "Six harvesting photodiodes", "label")
    text(221, 201, "Two aligned columns and three rows.")
    text(221, 221, "Keep all six optical windows exposed.", "dim")
    text(221, 247, f"{check.HAGALU_WAIST:.2f} × {band:.2f} mm fold neck", "label")
    if crossings != {"VCC", "GND"}:
        raise ValueError(f"Unexpected traces through the bend: {sorted(crossings)}")
    text(221, 267, "Only covered VCC and GND cross.")
    text(221, 297, "Radio, supervisor and wire lands", "label")
    text(221, 317, "AE1 RF · 31 mm arm exits right.")
    text(221, 338, "AE2 GND · optional 31 mm arm exits left.")
    text(221, 358, "Insulate each joint and anchor its wire root.", "dim")
    text(221, 394, f"{neck:.2f} mm cut neck", "label")
    text(221, 414, f"Cut across the marked line at Y {cut:.2f} mm.")
    text(221, 434, f"Flat body after trim · {width:.2f} × {cut-top:.2f} mm.", "dim")
    text(221, 467, "Four programming holes", "label")
    text(221, 488, "Four smaller copper dots are for debugging.")

    text(512, 154, "Bring the backs together. Keep the diode windows exposed to light.")
    sx, sy, section_scale = 829, 235, 30
    emit(f'<g transform="translate({sx} {sy}) scale({section_scale})">')
    # The flat bays and components follow the CAD. The formed end profile is illustrative.
    bond = .10
    lower = 2*thick + bond
    upper_length, lower_length = axis-top, cut-axis
    rect(-upper_length, 0, upper_length, thick, "#dfb766", 0, "#7b6b45", .022)
    rect(-lower_length, thick+bond, lower_length, thick, "#dfb766", 0, "#7b6b45", .022)
    overlap = min(upper_length, lower_length)
    rect(-overlap+.55, thick, overlap-1.1, bond, "#6a9991")
    path(f"M0 {thick/2}C.27 .04 .48 -.09 .59 -.03S.80 .24 .66 .32S.29 {lower-thick/2} 0 {lower-thick/2}",
         "#917139", thick)
    # Project from the board's right edge. Components sharing a row can overlap in elevation.
    heights = {**{ref: .77 for ref in check.DIODES}, "U1": .85, "U2": .40}
    for ref in sorted(heights, key=lambda ref: footprints[ref].GetX()):
        f = footprints[ref]
        _, yc = check.xy(f.GetPosition())
        theta = math.radians(f.GetOrientationDegrees())
        w, h = dims.get(ref, (2, 1.25))
        longitudinal = w * abs(math.sin(theta)) + h * abs(math.cos(theta))
        on_bank = yc < start
        if not on_bank and yc <= end:
            raise ValueError(f"{ref} lies in the bend")
        at = yc-axis if on_bank else axis-yc
        z = -heights[ref] if on_bank else lower
        fill = "#3a605a" if ref == "U2" else "#344b5a"
        rect(at-longitudinal/2, z, longitudinal, heights[ref], fill, .05)
        if ref in ("U1", "U2"):
            emit(f'<text x="{at:.4f}" y="{z+heights[ref]/2+.12:.4f}" text-anchor="middle" '
                 f'style="font-size:.42px;fill:white">{ref}</text>')
    emit('</g>')
    path(f"M695 {sy+(thick+bond/2)*section_scale:.2f}l-18 42h-55", "#6c837e", 1)
    text(515, 298, "≤0.10 mm target between bonded faces", "label")
    path(f"M{sx+24} {sy+4}h14", "#6c837e", 1)
    text(877, sy-4, "One-time crease", "label")
    text(877, sy+17, "Profile illustrative", "dim")
    text(512, 357, "Fold once and retain the backs together", "head")
    text(512, 389, "Insulate both antenna joints and route the wires out at the edges.")
    text(512, 413, "Check the bond height locally. Keep adhesive out of the neck.")
    text(512, 445, "JLC must qualify the formed profile for the quoted laminate.")
    text(512, 469, "Measure the final gap and check both traces on a formed sample.", "dim")
    text(512, 496, f"Nominal folded plan · {width:.2f} × {max(upper_length, lower_length):.2f} mm before wire and bend protrusion.", "dim")
    rect(32, 525, 996, 78, "#eaf1ed", 5)
    text(48, 553, "Straight form", "label")
    text(164, 553, f"{width:.2f} × {straight_len:.2f} mm after trim. Keep its {straight_end-straight_start:.2f} mm band flat. Both forms retain a {bay:.2f} mm radio bay.")
    text(48, 579, f"Flat dimensions come from saved CAD. The laminate is modeled at {thick:.3f} mm. The face gap is an assembly target.","dim")
    emit('</svg>')
    output.write_text("\n".join(drawing)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("hagalu-assembly.svg"))
    parser.add_argument("--fold-board", type=Path, default=check.BOARDS["fold"])
    parser.add_argument("--straight-board", type=Path, default=check.BOARDS["straight"])
    args = parser.parse_args()
    draw(args.output, args.fold_board, args.straight_board)
