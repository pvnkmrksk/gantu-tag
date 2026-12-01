#!/usr/bin/env python3
"""Compare the saved Irulu V1 and flex layouts. Run with KiCad's pcbnew Python."""
import argparse
import hashlib
from pathlib import Path
from xml.etree import ElementTree as ET

import pcbnew as k


HERE = Path(__file__).resolve().parent
PILOT_PARTS = ('C1', 'C2', 'C4', 'R1', 'U1', 'Y1')
ANTENNA = ('AE1', 'AE2')
ADDITIONS = ('C3', 'R2', 'R3', 'SW1')
SCALE = 35  # SVG units per millimetre in both plan views
CENTERS = (211, 627)
ORIGIN_Y = 260
INK = '#213942'
OLD = '#315c62'
NEW = '#b14f22'


def xy(point):
    return k.ToMM(point.x), k.ToMM(point.y)


def ring(polygon):
    return [xy(polygon.CPoint(i)) for i in range(polygon.PointCount())]


def trim(board, pilot):
    marks = [d for d in board.GetDrawings() if isinstance(d, k.PCB_TEXT)]
    if pilot:
        text, = [d for d in marks if d.GetLayer() == k.F_SilkS and d.GetText() == 'CUT']
        lines = [d for d in board.GetDrawings() if isinstance(d, k.PCB_SHAPE)
                 and d.GetLayer() == k.F_SilkS and d.GetShape() == k.SHAPE_T_SEGMENT
                 and d.GetStart().y == d.GetEnd().y
                 and 0 < text.GetY() - d.GetStart().y < k.FromMM(0.8)
                 and min(d.GetStart().x, d.GetEnd().x) < text.GetX() < max(d.GetStart().x, d.GetEnd().x)]
        line, = lines
        return k.ToMM(line.GetStart().y)
    mark, = [d for d in marks if d.GetLayer() == k.Dwgs_User and d.GetText().startswith('TAIL CUT')]
    return k.ToMM(mark.GetY())


def retained_outline(board, cut):
    poly = k.SHAPE_POLY_SET()
    if not board.GetBoardPolygonOutlines(poly, False) or poly.OutlineCount() != 1:
        raise ValueError('A single closed board outline is required.')
    points = ring(poly.COutline(0))
    body = []
    for (x0, y0), (x1, y1) in zip(points[-1:] + points[:-1], points):
        if (y0 < cut) != (y1 < cut):
            body.append((x0 + (cut - y0) * (x1 - x0) / (y1 - y0), cut))
        if y1 < cut:
            body.append((x1, y1))
    if len(body) == len(points) or len(body) < 3:
        raise ValueError('The marked shear line must separate the programming head from the tag.')
    return body


def hull(points):
    # The fitted packages have convex body outlines; U1 also has a pin-one diagonal.
    points = sorted(set(points))
    def half(sequence):
        result = []
        for p in sequence:
            while len(result) > 1:
                a, b = result[-2:]
                if (b[0]-a[0]) * (p[1]-a[1]) > (b[1]-a[1]) * (p[0]-a[0]):
                    break
                result.pop()
            result.append(p)
        return result
    return half(points)[:-1] + half(reversed(points))[:-1]


def body_outline(fp):
    vertices = []
    for d in fp.GraphicalItems():
        if d.GetLayer() != k.F_Fab or not isinstance(d, k.PCB_SHAPE):
            continue
        if d.GetShape() == k.SHAPE_T_SEGMENT:
            vertices.extend((xy(d.GetStart()), xy(d.GetEnd())))
        elif d.GetShape() == k.SHAPE_T_RECT:
            vertices.extend(xy(p) for p in d.GetRectCorners())
        elif d.GetShape() == k.SHAPE_T_POLY:
            vertices.extend(ring(d.GetPolyShape().COutline(0)))
        else:
            raise ValueError(f'{fp.GetReference()} has an unexpected body shape.')
    outline = hull(vertices)
    if len(outline) < 3:
        raise ValueError(f'{fp.GetReference()} needs a body outline on F.Fab.')
    return outline


def element(root, tag, **attrs):
    return ET.SubElement(root, tag, {key.replace('_', '-'): str(value) for key, value in attrs.items()})


def label(root, x, y, message, size=14, color=INK, anchor='start', weight=400, **extra):
    element(root, 'text', x=f'{x:.2f}', y=f'{y:.2f}', fill=color, font_size=size,
            text_anchor=anchor, font_weight=weight, **extra).text = message


def polygon(root, coords, fill, **options):
    return element(root, 'polygon', points=' '.join(f'{x:.2f},{y:.2f}' for x, y in coords),
                   fill=fill, **options)


def line(root, points, color, width=1.1, **options):
    return element(root, 'polyline', points=' '.join(f'{x:.2f},{y:.2f}' for x, y in points), fill='none',
            stroke=color, stroke_width=width, stroke_linecap='round', stroke_linejoin='round', **options)


def placements(board):
    return {fp.GetReference(): fp for fp in board.GetFootprints()}


def verify(old, new):
    if not all(ref in new for ref in (*PILOT_PARTS, *ANTENNA, *ADDITIONS)):
        raise ValueError('The flex file lacks an expected pilot or activity footprint.')
    fitted = {r for r, fp in new.items() if not fp.IsExcludedFromBOM() and not fp.IsDNP()}
    if fitted != set(PILOT_PARTS + ADDITIONS):
        raise ValueError(f'Expected the four-part pilot derivative. Fitted references are {sorted(fitted)}.')
    for ref in PILOT_PARTS + ANTENNA:
        a, b = old[ref], new[ref]
        angle_error = abs((b.GetOrientationDegrees() - a.GetOrientationDegrees() + 180) % 360 - 180)
        if (b.GetPosition() - a.GetPosition()).EuclideanNorm() > k.FromMM(.001) or angle_error > .001:
            raise ValueError(f'{ref} moved from its fabricated placement.')
        for pad in a.Pads():
            if not pad.GetNumber():  # The QFN also carries two anonymous paste apertures.
                continue
            other = b.FindPadByNumber(pad.GetNumber())
            if other is None or pad.GetPosition() != other.GetPosition() or pad.GetSize() != other.GetSize():
                raise ValueError(f'{ref} pad {pad.GetNumber()} differs from the pilot.')
        if a.GetLayer() != b.GetLayer():
            raise ValueError(f'{ref} changed assembly side.')


def render(pilot_path, flex_path, output):
    pilot, flex = (k.LoadBoard(str(path)) for path in (pilot_path, flex_path))
    old, new = placements(pilot), placements(flex)
    verify(old, new)
    origin = xy(old['BT1'].GetPosition())
    cuts = [trim(pilot, True), trim(flex, False)]
    outlines = [retained_outline(b, cut) for b, cut in zip((pilot, flex), cuts)]
    root = ET.Element('svg', {'xmlns': 'http://www.w3.org/2000/svg', 'width':'838',
                      'height':'540', 'viewBox':'0 0 838 540', 'font-family':'Inter, Helvetica, Arial, sans-serif',
                      'role':'img', 'aria-labelledby':'title description'})
    element(root, 'title', id='title').text = 'Irulu V1 and the pilot-derived flex, at the same scale'
    element(root, 'desc', id='description').text = (
        'Component-side views after removing each programming head. All six original placements and '
        'both antenna pads match. The flex adds a motion switch and three passive components.')
    for role, path in [('pilot', pilot_path), ('flex', flex_path)]:
        element(root, 'metadata', id=f'{role}-source').text = f'{path.name} sha256={hashlib.sha256(path.read_bytes()).hexdigest()}'
    element(root, 'rect', width=838, height=540, fill='#faf9f5')
    label(root, 30, 40, 'Irulu ' + chr(183) + ' pilot and motion revision', 28, weight=650)
    label(root, 31, 67, 'Component side after cutting off the programming head. Both views use the same scale.', 15)
    line(root, [(30,84), (808,84)], '#c4c7bd')
    for i, (fps, body) in enumerate(zip((old, new), outlines)):
        center = CENTERS[i]
        def project(p):
            return center + (p[0] - origin[0]) * SCALE, ORIGIN_Y + (p[1] - origin[1]) * SCALE
        tag = element(root, 'g', id=('fabricated-v1','motion-flex')[i])
        label(tag, center, 114, ('Fabricated V1', 'Pilot-derived flex')[i], 18, anchor='middle', weight=650)
        polygon(tag, map(project, body), '#f1dfaf', stroke='#8d794b', stroke_width=1.6)
        if i:
            polygon(tag, map(project, outlines[0]), 'none', stroke='#766a4d', stroke_width=1.2,
                    stroke_dasharray='4 4')
        for ref in (*PILOT_PARTS, *ANTENNA, 'BT1', *(ADDITIONS if i else ())):
            fp = fps[ref]
            color = NEW if ref in ADDITIONS else OLD
            group = element(tag, 'g', id=f'{ref}-{i}')
            element(group, 'title').text = f'{ref} · {fp.GetValue()}'
            for p in fp.Pads():
                if not p.IsOnLayer(k.F_Cu):
                    continue
                pad = ring(p.GetEffectivePolygon(k.F_Cu).COutline(0))
                if max(y for _, y in pad) > cuts[i]:
                    raise ValueError(f'The trim line intersects {ref}.')
                land_color = '#c58e32' if ref in ANTENNA else '#9f5038' if ref == 'BT1' else '#e6d8ad'
                polygon(group, map(project, pad), land_color, stroke='#88784e', stroke_width=.6)
                if ref == 'BT1' and p.GetNumber() == '1':
                    px, py = project(xy(p.GetPosition()))
                    label(group, px, py+4.3, '+', 14, '#fffaf0', 'middle', 650)
            if ref in (*PILOT_PARTS, *ADDITIONS):
                polygon(group, map(project, body_outline(fp)), color, stroke='#314244' if ref in PILOT_PARTS else '#8b3817',
                        stroke_width=.7)
            x, y = project(xy(fp.GetPosition()))
            if ref in ('C1','U1','Y1','SW1'):
                label(group, x, y+4, ref, 11 if ref == 'Y1' else 13,
                      color='#fffaf0', anchor='middle', weight=650)
            if ref in ('C2','C4','R1'):
                rotation = -90 if abs(fp.GetOrientationDegrees()) == 90 else 0
                label(group, x, y+3.5, ref, 10.5, '#fffaf0', 'middle', 650,
                      transform=f'rotate({rotation} {x:.2f} {y:.2f})')
            if ref in ANTENNA:
                label(group, x, y+3.7, 'A' if ref == 'AE1' else 'G', 11,
                      color='#3d321b', anchor='middle', weight=650)
        if i:
            # Each callout follows its physical pad pair if its placement is refined.
            for ref, offset, dy, anchor in [('C3', 88, -24, 'start'), ('R2', -46, 9, 'end'), ('R3', 46, 9, 'start')]:
                x, y = project(xy(fps[ref].GetPosition()))
                sign = 1 if offset > 0 else -1
                line(tag, [(x + sign*5, y), (x + sign*14, y+dy), (x+offset, y+dy)], NEW)
                label(tag, x+offset+sign*3, y+dy+4, ref, 12, NEW, anchor, 650)
        xs, ys = zip(*body)
        label(tag, center, 461, f'{max(xs)-min(xs):.2f} × {max(ys)-min(ys):.2f} mm after trim',
              14, anchor='middle')
    line(root, [(30,477), (808,477)], '#c4c7bd')
    element(root, 'rect', x=32, y=495, width=12, height=12, fill=OLD)
    label(root, 52, 506, 'Six pilot components', 13)
    element(root, 'rect', x=201, y=495, width=12, height=12, fill=NEW)
    label(root, 221, 506, 'Motion switch + three passives', 13)
    label(root, 32, 528, 'A / G = antenna and optional ground wire lands', 12)
    label(root, 341, 528, '+ = insulated battery lead', 12)
    line(root, [(470,501),(504,501)], '#766a4d', 1.2, stroke_dasharray='4 4')
    label(root, 512, 506, 'Pilot outline', 13)
    line(root, [(752,504),(752,498),(752+SCALE,498),(752+SCALE,504)], INK, 1.5)
    label(root, 752+SCALE/2, 521, '1 mm', 12, anchor='middle')
    ET.indent(root)
    ET.ElementTree(root).write(output, encoding='utf-8', xml_declaration=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', type=Path, default=HERE.parents[1] / 'irulu/insect_tag_v8_battery.kicad_pcb')
    parser.add_argument('--flex', type=Path, default=HERE / 'irulu_337_flex.kicad_pcb')
    parser.add_argument('--output', type=Path, default=HERE / 'pilot-comparison.svg')
    args = parser.parse_args()
    render(args.pilot, args.flex, args.output)
