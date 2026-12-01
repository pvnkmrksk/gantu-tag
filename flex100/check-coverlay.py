#!/usr/bin/env python3
"""Measure saved KiCad mask apertures against copper on the same face."""

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
import hashlib
import itertools
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pcbnew as k

from check import BOARDS


HERE = Path(__file__).resolve().parent
OPENING_TO_TRACE = k.FromMM(.15)
MIN_WEB = k.FromMM(.50)
STANDARD_EXPANSION = k.FromMM(.10)
FACES = ((k.F_Cu, k.F_Mask, "F"), (k.B_Cu, k.B_Mask, "B"))
KINDS = ("trace", "via", "pad", "zone")


@dataclass
class Copper:
    kind: str
    name: str
    net: str
    shape: object
    uuid: str


@dataclass
class Aperture:
    ref: str
    pin: str
    net: str
    package: str
    uuid: str
    expansion: int
    shape: object

    @property
    def label(self):
        return f"{self.ref}.{self.pin}"


def mm(length):
    return round(k.ToMM(length), 4)


def bbox_gap(a, b):
    dx = max(a.GetLeft() - b.GetRight(), b.GetLeft() - a.GetRight(), 0)
    dy = max(a.GetTop() - b.GetBottom(), b.GetTop() - a.GetBottom(), 0)
    return max(dx, dy)


def distance(a, b):
    """Native shape collision includes rounded pads, line widths and pour cutouts."""
    if a.Collide(b, 0):
        return 0
    lo = bbox_gap(a.BBox(), b.BBox())
    hi = max(lo + 1000, 1000)
    while not a.Collide(b, hi):
        hi *= 2
    while hi-lo > 100:  # <0.1 µm in KiCad coordinates
        mid = (hi+lo)//2
        if a.Collide(b, mid):
            hi = mid
        else:
            lo = mid
    return (lo+hi)//2


def nearest(opening, shapes):
    bounds = opening.shape.BBox()
    candidates = [
        (bbox_gap(bounds, c.shape.BBox()), i, c) for i, c in enumerate(shapes)
        if c.uuid != opening.uuid and not (opening.net and c.net == opening.net)
    ]
    best = None
    for lower, _, c in sorted(candidates):
        if best and lower >= best[0]:
            break
        gap = distance(opening.shape, c.shape)
        if best is None or gap < best[0]:
            best = gap, c
    return best


def package_kind(footprint):
    lib_id = footprint.GetFPIDAsString().upper()
    for name in ("DSBGA", "QFN", "X2SON"):
        if name in lib_id:
            return name
    return "other"


def geometry(board, layer, mask, standard, unit=None):
    copper = defaultdict(list)
    openings = []
    drawings = list(board.GetDrawings())
    for fp in board.GetFootprints():
        if unit and not fp.GetReference().endswith("_"+unit):
            continue
        drawings.extend(fp.GraphicalItems())
        for pad in fp.Pads():
            ref, pin = fp.GetReference(), pad.GetNumber()
            net, uid = pad.GetNetname(), pad.m_Uuid.AsString()
            if pad.IsOnLayer(layer):
                copper["pad"].append(Copper("pad", f"{ref}.{pin}", net,
                                            pad.GetEffectiveShape(layer), uid))
            if pad.IsOnLayer(mask):
                expansion = pad.GetSolderMaskExpansion(mask)
                if standard:
                    expansion = max(expansion, STANDARD_EXPANSION)
                shape = k.SHAPE_POLY_SET()
                pad.TransformShapeToPolygon(shape, layer, expansion, 100, k.ERROR_OUTSIDE)
                if shape.OutlineCount():
                    openings.append(Aperture(ref, pin, net, package_kind(fp), uid, expansion, shape))
    for item in drawings:
        if item.GetLayer() == mask:
            raise ValueError("A graphic creates a mask aperture without a pad net. Extend the audit for "
                             f"{item.m_Uuid.AsString()} before interpreting the report.")
        if item.GetLayer() == layer:
            raise ValueError(f"Unsupported copper graphic {item.m_Uuid.AsString()}")
    for item in board.GetTracks():
        if unit and not item.GetNetname().startswith(unit+"-"):
            continue
        is_via = isinstance(item, k.PCB_VIA)
        if not item.IsOnLayer(layer):
            continue
        uid = item.m_Uuid.AsString()
        kind = "via" if is_via else "trace"
        x, y = item.GetStart()
        name = f"{kind} at {mm(x):.4f}, {mm(y):.4f}"
        copper[kind].append(Copper(kind, name, item.GetNetname(), item.GetEffectiveShape(layer), uid))
        if is_via and not item.IsTented(layer == k.F_Cu):
            raise ValueError(f"Untented {name} makes another aperture. Extend the audit for that opening.")
    # The panel check measures individual pad, via and trace clearances within a unit.
    # Panel zones are refilled against the carrier and aren't part of this comparison.
    for zone in ([] if unit else board.Zones()):
        if zone.GetIsRuleArea() or not zone.IsOnLayer(layer):
            continue
        fill = zone.GetFilledPolysList(layer)
        if fill.OutlineCount():
            copper["zone"].append(Copper("zone", zone.GetZoneName(), zone.GetNetname(), fill,
                                         zone.m_Uuid.AsString()))
    return sorted(openings, key=lambda a: (a.ref, a.pin)), copper


def narrow_webs(openings):
    nearby = defaultdict(list)
    rows = []
    for a, b in itertools.combinations(openings, 2):
        if a.shape.Collide(b.shape, MIN_WEB-100):
            nearby[a.uuid].append(b)
            nearby[b.uuid].append(a)
            rows.append(dict(first=a.label, second=b.label, gap_mm=mm(distance(a.shape, b.shape))))
    return nearby, rows


def hull(shapes):
    points = sorted({(v.x, v.y) for shape in shapes for i in range(shape.OutlineCount())
                     for v in shape.COutline(i).CPoints()})

    def half(points):
        result = []
        for x, y in points:
            while len(result) >= 2:
                (a, b), (c, d) = result[-2:]
                if (c-a)*(y-b) - (d-b)*(x-a) > 0:
                    break
                result.pop()
            result.append((x, y))
        return result

    poly = k.SHAPE_POLY_SET()
    poly.NewOutline()
    for x, y in half(points)[:-1] + half(reversed(points))[:-1]:
        poly.Append(x, y)
    return poly


def gang_windows(openings, copper):
    packages = defaultdict(list)
    for a in openings:
        if a.package != "other":
            packages[a.ref].append(a)
    rows = []
    for ref, pads in packages.items():
        envelope = hull([p.shape for p in pads])
        own_pads = {p.uuid for p in pads}
        nets = {p.net for p in pads if p.net}
        for shapes in copper.values():
            for c in shapes:
                if c.uuid not in own_pads and envelope.Collide(c.shape, 0):
                    rows.append(dict(ref=ref, package=pads[0].package, kind=c.kind, feature=c.name,
                                     net=c.net, net_on_package=c.net in nets, uuid=c.uuid))
    return rows


def audit(path, form, destination, unit=None):
    board = k.LoadBoard(str(path))
    kinds = ("trace", "via", "pad") if unit else KINDS
    rows, webs, windows, groups = [], [], [], []
    for case, standard in (("native", False), ("plus_0.10", True)):
        for layer, mask, side in FACES:
            openings, copper = geometry(board, layer, mask, standard, unit)
            nearby, pairs = narrow_webs(openings)
            base = {"scenario": case, "face": side}
            webs.extend(base | row for row in pairs)
            windows.extend(base | row for row in gang_windows(openings, copper))
            for a in openings:
                neighbors = nearby[a.uuid]
                row = base | dict(ref=a.ref, pin=a.pin, net=a.net, package=a.package,
                                  expansion_mm=mm(a.expansion),
                                  nearest_web_class=("other footprint" if any(p.ref != a.ref for p in neighbors)
                                                     else "same footprint" if neighbors else "separable"))
                for kind in kinds:
                    found = nearest(a, copper[kind])
                    if found:
                        gap, obj = found
                        row[kind+"_mm"] = mm(gap)
                        row[kind+"_net"] = obj.net
                        row[kind+"_feature"] = obj.name
                        row[kind+"_uuid"] = obj.uuid
                        if kind == "trace":
                            row["below_trace_spacing"] = gap < OPENING_TO_TRACE-100
                rows.append(row)
        for ref in sorted({r["ref"] for r in rows}):
            refrows = [r for r in rows if r["scenario"] == case and r["ref"] == ref]
            low = [r for r in refrows if r.get("below_trace_spacing")]
            if refrows:
                groups.append(dict(scenario=case, ref=ref, package=refrows[0]["package"],
                                   openings=len(refrows), below_trace_spacing=len(low),
                                   minimum_trace_mm=min((r["trace_mm"] for r in refrows if "trace_mm" in r),
                                                        default=None),
                                   separable_openings=sum(r["nearest_web_class"] == "separable" for r in refrows)))
    for filename, data in (("openings", rows), ("webs", webs), ("package-windows", windows), ("by-ref", groups)):
        with (destination/f"{form}-{filename}.csv").open("w", newline="") as stream:
            fields = list(dict.fromkeys(key for row in data for key in row))
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(data)
    summary = {}
    for case in ("native", "plus_0.10"):
        subset = [r for r in rows if r["scenario"] == case and "trace_mm" in r]
        low = [r for r in subset if r["below_trace_spacing"]]
        if not subset:
            raise ValueError(f"No {case} pad-to-trace measurements for {form} in {path}")
        worst = min(subset, key=lambda r: r["trace_mm"])
        summary[case] = dict(openings=len(subset), below_trace_spacing=len(low),
                             by_ref=dict(sorted(Counter(r["ref"] for r in low).items())),
                             separable_below=sum(r["nearest_web_class"] == "separable" for r in low),
                             copper_contacts={kind: sum(r.get(kind+"_mm") == 0 for r in subset)
                                              for kind in kinds},
                             worst={s: worst[s] for s in ("ref", "pin", "face", "trace_mm", "trace_net")})
        print(f"{form:8} {case:9} {len(low):2}/{len(subset):2} openings below 0.15 mm, "
              f"minimum {worst['trace_mm']:.4f} mm at {worst['ref']}.{worst['pin']} {worst['face']}")
    result = dict(board=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), results=summary)
    if unit:
        result.update(unit=unit, copper_kinds=list(kinds))
    return result


def write_plot(data, path):
    height = 118 + len(data)*46
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=f"0 0 750 {height}",
                     role="img", attrib={"aria-labelledby": "title desc", "font-family": "sans-serif"})
    ET.SubElement(svg, "title", id="title").text = "Minimum coverlay opening to a foreign-net trace"
    ET.SubElement(svg, "desc", id="desc").text = (
        "For each board, the dot marks the drawn opening. The diamond marks expansion to at least "
        "0.10 mm. The dashed line shows the 0.15 mm JLC spacing. Counts show apertures below that spacing.")
    ET.SubElement(svg, "metadata").text = json.dumps({f: item["sha256"] for f, item in data.items()})

    def mark(tag, **attrs):
        return ET.SubElement(svg, tag, {key.replace("_","-"): str(v) for key, v in attrs.items()})

    def label(x, y, value, size=14, **attrs):
        mark("text", x=x, y=y, font_size=size, fill="#172e36", **attrs).text = value

    left, scale = 153, 2380
    mark("rect", x=0, y=0, width=750, height=height, fill="white")
    label(16, 27, "Minimum distance to a foreign-net trace (mm)", 19, font_weight="bold")
    mark("circle", cx=22, cy=52, r=5, fill="#156a72")
    label(35, 57, "Drawn opening")
    mark("polygon", points="174,45 181,52 174,59 167,52", fill="#a75324")
    label(187, 57, "Opening expanded to at least 0.10 mm per edge")
    for tick in (0, .05, .10, .15):
        x = left + tick*scale
        mark("line", x1=x, x2=x, y1=85, y2=height-38, stroke="#536c74" if tick == .15 else "#d8e0e1",
             stroke_dasharray="4 3" if tick == .15 else "none")
        label(x, height-18, f"{tick:.2f}", text_anchor="middle")
    label(545, 82, "Below 0.15 mm", 13, font_weight="bold")
    names = {"fold":"Hagalu folded", "straight":"Hagalu straight", "irulu":"Irulu",
             "HS":"Hagalu flat", "HF":"Hagalu folded", "IR":"Irulu V1", "IM":"Irulu motion"}
    for idx, form in enumerate(data):
        y = 107 + idx*46
        label(16, y+5, names.get(form, form))
        native, expanded = (data[form]["results"][c] for c in ("native", "plus_0.10"))
        a, b = (left + d["worst"]["trace_mm"]*scale for d in (native, expanded))
        mark("line", x1=a, x2=b, y1=y, y2=y, stroke="#788e94", stroke_width=2)
        mark("circle", cx=a, cy=y, r=5, fill="#156a72")
        mark("polygon", points=f"{b},{y-7} {b+7},{y} {b},{y+7} {b-7},{y}", fill="#a75324")
        label(545, y+5, f'{native["below_trace_spacing"]}/{native["openings"]} drawn · '
              f'{expanded["below_trace_spacing"]}/{expanded["openings"]} expanded')
    ET.indent(svg)
    ET.ElementTree(svg).write(path, encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--forms", nargs="+", choices=list(BOARDS))
    sources.add_argument("--panel", action="store_true", help=(
        "measure the first unit of each populated design on the saved batch panel; "
        "includes same-unit trace, via and pad geometry on both faces"))
    parser.add_argument("--irulu", type=Path, help="Irulu candidate to audit in place of the released source")
    parser.add_argument("--plot", type=Path, help="also publish the summary SVG at this path")
    args = parser.parse_args()
    if args.panel and args.irulu:
        parser.error("--irulu selects a standalone board and cannot be used with --panel")
    args.output = args.output or HERE/"review"/("batch1" if args.panel else "coverlay")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.panel:
        config = json.loads((HERE/"panel"/"panel.json").read_text())
        path = HERE/"panel"/(config["name"]+".kicad_pcb")
        designs = dict.fromkeys(code for row in config["rows"] for code in row)
        data = {code: audit(path, code, args.output, unit=code+"01") for code in designs}
    else:
        boards = dict(BOARDS)
        if args.irulu:
            boards["irulu"] = args.irulu
        data = {form: audit(boards[form], form, args.output) for form in args.forms or boards}
    (args.output/"summary.json").write_text(json.dumps(data, indent=2)+"\n")
    write_plot(data, args.output/"clearances.svg")
    if args.plot:
        write_plot(data, args.plot)


if __name__ == "__main__":
    main()
