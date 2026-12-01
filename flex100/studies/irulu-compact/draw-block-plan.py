#!/usr/bin/env python3
"""Draw the compact Irulu block plan beside the earlier compact study at the same scale.

Run with KiCad's Python from the repository root:
    python3 flex100/studies/irulu-compact/draw-block-plan.py
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
from xml.etree import ElementTree as ET

import pcbnew as k

HERE = Path(__file__).resolve().parent
cad = runpy.run_path(str(HERE.parents[1] / 'irulu/draw-pilot-comparison.py'))
xy, ring, element, label, polygon, line = (cad[n] for n in ('xy', 'ring', 'element', 'label', 'polygon', 'line'))
SCALE = 39
PARTS = set(cad['PILOT_PARTS'] + cad['ADDITIONS'])
NET = {'VCC': '#b4473a', '/EN': '#7d4f9e', '/XO_N': '#b9822a', '/XO_P': '#b9822a', '/RF': '#256782',
       '/GPIO2': '#2f8a78', '/SW_RAW': '#2f8a78', '/RXD': '#6b7378', '/TXD': '#6b7378', 'GND': '#59656b'}


def span(points):
    return max(math.dist(a, b) for a in points for b in points)


def panel(root, path, centre, heading, plan=None):
    board = k.LoadBoard(str(path))
    fps = cad['placements'](board)
    cut = cad['trim'](board, False)
    body = cad['retained_outline'](board, cut)
    origin = xy(fps['BT1'].GetPosition())

    def project(p):
        return centre + (p[0]-origin[0])*SCALE, 250 + (p[1]-origin[1])*SCALE

    element(root, 'metadata').text = f'{path.name} sha256 {hashlib.sha256(path.read_bytes()).hexdigest()}'
    label(root, centre, 92, heading, 17, anchor='middle', weight=650)
    polygon(root, map(project, body), '#f4e8c9', stroke='#87754e', stroke_width=1.4)
    cx, cy = project(origin)
    element(root, 'circle', cx=cx, cy=cy, r=2.4*SCALE, fill='none', stroke='#a1977c',
            stroke_width=1.0, stroke_dasharray='4 4')
    if plan is None:  # earlier study: show its routed RF line
        for t in board.GetTracks():
            if t.GetNetname() == '/RF' and not isinstance(t, k.PCB_VIA):
                line(root, [project(xy(t.GetStart())), project(xy(t.GetEnd()))], '#4d89a1', SCALE*k.ToMM(t.GetWidth()))
    else:
        u = plan['u1_board']
        rel = lambda p: project((u[0]+p[0], u[1]+p[1]))
        for t in plan['traces']:
            dash = {'stroke_dasharray': '3 3', 'stroke_opacity': .55} if t['layer'] == 'B' else {'stroke_opacity': .85}
            line(root, [rel(p) for p in t['path']], NET.get(t['net'], '#555'), max(1.6, SCALE*t['width']), **dash)
        for v in plan['vias']:
            x, y = rel(v['at'])
            element(root, 'circle', cx=x, cy=y, r=SCALE*v['diameter']/2, fill='#eef0ea',
                    stroke=NET.get(v['net'], '#555'), stroke_width=1.1)
    for ref in (*sorted(PARTS), 'AE1', 'AE2', 'BT1'):
        fp = fps[ref]
        for p in fp.Pads():
            if not p.GetNumber() or not p.IsOnLayer(k.F_Cu):
                continue
            colour = {'BT1': '#b95b3e', 'AE1': '#256782', 'AE2': '#d5ba79'}.get(ref, '#d8c391')
            polygon(root, map(project, ring(p.GetEffectivePolygon(k.F_Cu).COutline(0))), colour,
                    stroke='#917e55', stroke_width=.55)
        if ref in PARTS:
            new = ref in cad['ADDITIONS']
            polygon(root, map(project, cad['body_outline'](fp)), '#b85e37' if new else '#3b5e63',
                    stroke='#75402b' if new else '#2f474a', stroke_width=.65)
            x, y = project(xy(fp.GetPosition()))
            big = ref in ('U1', 'Y1', 'C1', 'SW1')
            if big or ref in ('C2', 'C4', 'R1'):
                label(root, x, y + (3.8 if big else 3), ref, 12 if big else 8, '#ffffff', 'middle', 650)
    for ref, sym, colour in (('BT1', '+', '#ffffff'), ('AE2', 'G', '#594720')):
        pads = [p for p in fps[ref].Pads() if p.IsOnLayer(k.F_Cu)]
        if pads:
            x, y = project(xy(pads[0].GetPosition()))
            label(root, x, y+3.2, sym, 10, colour, 'middle', 650)
    ax, ay = xy(fps['AE1'].GetPosition())
    end = project((ax+1.25, ay))
    line(root, [project((ax, ay)), end], '#155674', 2.5)
    label(root, end[0], end[1]-8, 'AE1', 11, '#155674', 'middle')
    xs, ys = zip(*body)
    w, h = max(xs)-min(xs), max(ys)-min(ys)
    area = 0.5*abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(body, body[1:]+body[:1])))
    label(root, centre, 478, f'{w:.2f} × {h:.2f} mm after trim', 15, anchor='middle', weight=650)
    label(root, centre, 498, f'{area:.1f} mm² · longest span {span(body):.2f} mm', 13, anchor='middle')
    return w, h, area


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study', type=Path, default=HERE.parent/'irulu-monopole/irulu_337_flex.kicad_pcb')
    parser.add_argument('--board', type=Path, default=HERE/'irulu_337_flex.kicad_pcb')
    parser.add_argument('--plan', type=Path, default=HERE/'block-plan.json')
    parser.add_argument('--output', type=Path, default=HERE/'block-plan.svg')
    args = parser.parse_args()
    root = ET.Element('svg', {'xmlns': 'http://www.w3.org/2000/svg', 'viewBox': '0 0 820 560', 'width': '820',
                              'height': '560', 'role': 'img', 'aria-labelledby': 'title desc',
                              'font-family': 'Inter,Helvetica,Arial,sans-serif'})
    element(root, 'title', id='title').text = 'Irulu compact block plan'
    element(root, 'desc', id='desc').text = ('Component side of the earlier compact study and the new block plan at the same scale, '
                                             'aligned on the 337 cell axis, with the planned routes and vias of the new plan.')
    element(root, 'rect', width=820, height=560, fill='#fbfaf6')
    label(root, 26, 36, 'Irulu · block plan before routing', 27, weight=650)
    label(root, 26, 59, 'Component side at the same scale. Dashed circle: 337 cell. Wire shown shortened.', 14)
    panel(root, args.study, 205, 'Earlier compact study')
    panel(root, args.board, 612, 'New block plan', json.loads(args.plan.read_text()))
    line(root, [(26, 515), (794, 515)], '#d5cec0')
    element(root, 'rect', x=28, y=528, width=11, height=11, fill='#b85e37')
    label(root, 46, 539, 'Motion switch + 0201s', 13)
    line(root, [(214, 534), (240, 534)], '#7d4f9e', 2)
    label(root, 246, 539, 'Planned front route', 13)
    line(root, [(384, 534), (410, 534)], '#b4473a', 2, stroke_dasharray='3 3', stroke_opacity=.55)
    label(root, 416, 539, 'Planned rear route', 13)
    element(root, 'circle', cx=556, cy=534, r=6, fill='#eef0ea', stroke='#59656b', stroke_width=1.1)
    label(root, 568, 539, 'Via', 13)
    label(root, 610, 539, '+  Battery lead', 13, '#93442f')
    line(root, [(733, 534), (733+SCALE, 534)], '#253e43', 2)
    label(root, 752, 552, '1 mm', 11, anchor='middle')
    ET.indent(root)
    ET.ElementTree(root).write(args.output, encoding='utf-8', xml_declaration=True)


if __name__ == '__main__':
    main()
