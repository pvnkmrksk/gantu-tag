#!/usr/bin/env python3
"""Draw the compact monopole placement study alongside the batch board using KiCad Python."""
import argparse
import hashlib
import math
from pathlib import Path
import runpy
from xml.etree import ElementTree as ET

import pcbnew as k


HERE = Path(__file__).resolve().parent
cad = runpy.run_path(str(HERE / 'draw-pilot-comparison.py'))
xy, ring, element, label, polygon, line = (cad[n] for n in ('xy', 'ring', 'element', 'label', 'polygon', 'line'))
SCALE = 39


def report_rf(board, name):
    """Sample actual opposite-face ground along each RF trace centerline."""
    copper = {}
    for layer in (k.F_Cu, k.B_Cu):
        ground = [z.GetFilledPolysList(layer) for z in board.Zones()
                  if z.IsOnLayer(layer) and not z.GetIsRuleArea() and z.GetNetname() == 'GND']
        ground += [p.GetEffectiveShape(layer) for fp in board.GetFootprints() for p in fp.Pads()
                   if p.IsOnLayer(layer) and p.GetNetname() == 'GND']
        ground += [t.GetEffectiveShape(layer) for t in board.GetTracks()
                   if t.IsOnLayer(layer) and t.GetNetname() == 'GND']
        copper[layer] = ground
    total = gap = 0.0
    vias = 0
    for t in board.GetTracks():
        if t.GetNetname() != '/RF':
            continue
        if isinstance(t, k.PCB_VIA):
            vias += 1
            continue
        if isinstance(t, k.PCB_ARC):
            raise ValueError('Support curved tracks before evaluating this RF route')
        a, b = xy(t.GetStart()), xy(t.GetEnd())
        length = math.dist(a, b)
        samples = max(1, math.ceil(length/.01))
        opposite = k.B_Cu if t.GetLayer() == k.F_Cu else k.F_Cu
        for i in range(samples):
            fraction = (i+.5)/samples
            point = k.VECTOR2I(*(k.FromMM(v+(w-v)*fraction) for v,w in zip(a,b)))
            probe = k.SHAPE_CIRCLE(point, 0)
            if not any(shape.Collide(probe, 0) for shape in copper[opposite]):
                gap += length/samples
        total += length
    print(f'{name}: {total:.2f} mm of RF trace, {vias} RF vias, '
          f'{gap:.2f} mm of centerline without opposite-face ground (0.01 mm sampling)')


def report_return(board, fps):
    """Check the full trace width and wire pad against the 337 return on the rear face."""
    ground = k.SHAPE_POLY_SET()
    feed = k.SHAPE_POLY_SET()
    for zone in board.Zones():
        if zone.IsOnLayer(k.B_Cu) and not zone.GetIsRuleArea() and zone.GetNetname() == 'GND':
            ground.BooleanAdd(zone.GetFilledPolysList(k.B_Cu))
    for fp in fps.values():
        for pad in fp.Pads():
            if pad.IsOnLayer(k.B_Cu) and pad.GetNetname() == 'GND':
                ground.BooleanAdd(pad.GetEffectivePolygon(k.B_Cu))
    for track in board.GetTracks():
        for layer, net, union in ((k.B_Cu, 'GND', ground), (k.F_Cu, '/RF', feed)):
            if track.IsOnLayer(layer) and track.GetNetname() == net:
                shape = k.SHAPE_POLY_SET()
                track.TransformShapeToPolygon(shape, layer, 0, k.FromMM(.0001), k.ERROR_INSIDE)
                union.BooleanAdd(shape)
    cell = fps['BT1'].FindPadByNumber('2').GetPosition()
    connected, = [k.SHAPE_POLY_SET(ground.CPolygon(i)) for i in range(ground.OutlineCount())
                  if ground.Contains(cell, i)]
    feed.BooleanSubtract(fps['U1'].FindPadByNumber('16').GetEffectivePolygon(k.F_Cu))
    wire_pad = k.SHAPE_POLY_SET(fps['AE1'].FindPadByNumber('1').GetEffectivePolygon(k.F_Cu))
    for name, shape in (('Trace outside U1.16', feed), ('AE1 wire land', wire_pad)):
        area = shape.Area()
        shape.BooleanSubtract(connected)
        missing = shape.Area() / k.FromMM(1)**2
        print(f'{name}: {100*(1-shape.Area()/area):.2f}% backed by connected battery ground, '
              f'{missing:.6f} mm² without backing')


def diagram(root, path, center, heading, study, pilot_outline):
    board = k.LoadBoard(str(path))
    report_rf(board, heading)
    fps = cad['placements'](board)
    if study:
        report_return(board, fps)
    cut = cad['trim'](board, False)
    retained = cad['retained_outline'](board, cut)
    origin = xy(fps['BT1'].GetPosition())

    def project(point):
        return center + (point[0] - origin[0]) * SCALE, 245 + (point[1] - origin[1]) * SCALE

    xs, ys = zip(*retained)
    components = set(cad['PILOT_PARTS'] + cad['ADDITIONS'])
    assert {f.GetReference() for f in fps.values() if not f.IsExcludedFromBOM() and not f.IsDNP()} == components
    assert all(fps[ref].GetLayer() == k.F_Cu for ref in components)
    meta = element(root, 'metadata', id='study-board' if study else 'batch-board')
    meta.text = hashlib.sha256(path.read_bytes()).hexdigest()
    label(root, center, 86, heading, 17, anchor='middle', weight=650)
    polygon(root, map(project, retained), '#f4e8c9', stroke='#87754e', stroke_width=1.4)
    polygon(root, map(project, pilot_outline), 'none', stroke='#82775b', stroke_width=1.0,
            stroke_dasharray='4 4')
    for t in board.GetTracks():
        if t.GetNetname() != '/RF':
            continue
        if isinstance(t, k.PCB_VIA):
            x, y = project(xy(t.GetPosition()))
            element(root, 'circle', cx=x, cy=y, r=SCALE*k.ToMM(t.GetWidth(k.F_Cu))/2,
                    fill='#eef6f6', stroke='#3f7587', stroke_width=1.2)
        else:
            dashed = {'stroke_dasharray':'3 3'} if t.GetLayer() == k.B_Cu else {}
            line(root, [project(xy(t.GetStart())), project(xy(t.GetEnd()))],
                 '#4d89a1', SCALE*k.ToMM(t.GetWidth()), **dashed)
    contacts = {}
    for ref in (*cad['PILOT_PARTS'], *cad['ADDITIONS'], *cad['ANTENNA'], 'BT1'):
        fp = fps[ref]
        for p in fp.Pads():
            if not p.IsOnLayer(k.F_Cu) or not p.GetNumber():
                continue
            pad = ring(p.GetEffectivePolygon(k.F_Cu).COutline(0))
            color = {'BT1':'#b95b3e', 'AE1':'#256782', 'AE2':'#d5ba79'}.get(ref, '#d8c391')
            polygon(root, map(project, pad), color, stroke='#917e55', stroke_width=.55)
            if ref in ('BT1','AE1','AE2'):
                contacts[ref] = xy(p.GetPosition())
        if ref not in components:
            continue
        new = ref in cad['ADDITIONS']
        polygon(root, map(project, cad['body_outline'](fp)), '#b85e37' if new else '#3b5e63',
                stroke='#75402b' if new else '#2f474a', stroke_width=.65)
        x, y = project(xy(fp.GetPosition()))
        if ref in ('U1','Y1','C1','SW1'):
            label(root, x, y+3.8, ref, 12, '#ffffff', 'middle', 650)
        if study and ref in ('R2','R3'):
            label(root, x, y+2.5, ref, 8, '#ffffff', 'middle', 650)
        if study and ref == 'C3':
            label(root, x-9, y+4, ref, 10, '#783a20', 'end')
        if study and ref == 'R1':
            label(root, x, y+3, ref, 9, '#ffffff', 'middle', 650)
    if study:
        # The wire tacks at the outer end of the dedicated positive pad.
        tack = (102.405, 97.042)
        front, = (p for p in fps['BT1'].Pads() if p.GetNumber() == '1' and p.IsOnLayer(k.F_Cu))
        point = k.VECTOR2I(*(k.FromMM(coord) for coord in tack))
        metal = k.SHAPE_POLY_SET(front.GetEffectivePolygon(k.F_Cu))
        metal.Deflate(k.FromMM(.125), k.CORNER_STRATEGY_ROUND_ALL_CORNERS, k.FromMM(.001))
        if not metal.Contains(point):
            raise ValueError('The marked Ø0.25 mm tack spot needs to fit inside the positive land.')
        contacts['BT1'] = tack
        tx, ty = project(tack)
        element(root, 'circle', cx=tx, cy=ty, r=SCALE*.125, fill='none',
                stroke='#fff0de', stroke_width=.8)
    for ref, symbol, color in [('AE2','G','#594720'), ('BT1','+','#ffffff')]:
        x, y = project(contacts[ref])
        label(root, x, y+3.2, symbol, 10, color, 'middle', 650)
    # Draw only the fitted wire. The sketch shortens its free length.
    ax, ay = contacts['AE1']
    dx, dy = ax - origin[0], ay - origin[1]
    dist = math.hypot(dx, dy)
    end = (ax + 1.35*dx/dist, ay + 1.35*dy/dist)
    line(root, [project((ax,ay)), project(end)], '#155674', 2.5)
    x, y = project(end)
    label(root, x, y-8, 'AE1', 11, '#155674', 'middle')
    width, height = max(xs)-min(xs), max(ys)-min(ys)
    label(root, center, 467, f'{width:.2f} × {height:.2f} mm after trim', 15, anchor='middle', weight=650)
    return {ref: (xy(fps[ref].GetPosition()), fps[ref].GetOrientationDegrees())
            for ref in components | {'BT1', 'AE1', 'AE2'}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', type=Path, default=HERE.parents[1]/'irulu/insect_tag_v8_battery.kicad_pcb')
    parser.add_argument('--batch', type=Path, default=HERE/'irulu_337_flex.kicad_pcb')
    parser.add_argument('--study', type=Path, default=HERE.parent/'studies/irulu-monopole/irulu_337_flex.kicad_pcb')
    parser.add_argument('--output', type=Path, default=HERE/'monopole-placement.svg')
    args = parser.parse_args()
    root = ET.Element('svg', {'xmlns':'http://www.w3.org/2000/svg', 'viewBox':'0 0 820 526',
                              'width':'820', 'height':'526', 'role':'img', 'aria-labelledby':'title desc',
                              'font-family':'Inter,Helvetica,Arial,sans-serif'})
    element(root, 'title', id='title').text = 'Irulu single-wire layout'
    element(root, 'desc', id='desc').text = 'Component-side views of the current batch layout and the revised, routed compact Irulu. Orange marks the passive motion switch and its three 0201 parts.'
    element(root, 'rect', width=820, height=526, fill='#fbfaf6')
    label(root, 26, 36, 'Irulu · single-wire layout', 27, weight=650)
    label(root, 26, 59, 'Component side at the same scale. Dashes show the fabricated V1 outline. Wire shown shortened.', 14)
    pilot = k.LoadBoard(str(args.pilot))
    outline = cad['retained_outline'](pilot, cad['trim'](pilot, True))
    old = diagram(root, args.batch, 202, 'Current batch layout', False, outline)
    new = diagram(root, args.study, 612, 'Revised compact Irulu', True, outline)
    for ref in ('U1','C4','BT1'):
        if old[ref] != new[ref]:
            raise ValueError(f'The compact board moved the fixed {ref} footprint')
    for ref in ('Y1','C1','R1','C2','C3','R2','R3','SW1'):
        (x0,y0), _ = old[ref]
        (x1,y1), _ = new[ref]
        print(f'{ref}: {x1-x0:+.3f} mm right, {y1-y0:+.3f} mm down from the routed motion board')
    line(root, [(26,482),(794,482)], '#d5cec0')
    element(root, 'rect', x=28, y=497, width=11, height=11, fill='#b85e37')
    label(root, 47, 508, 'Motion switch and three passives', 13)
    label(root, 294, 508, '+  Battery lead', 13, '#93442f')
    label(root, 421, 508, 'G  Optional ground pad, leave bare', 13, '#65552c')
    line(root, [(733,502),(733+SCALE,502)], '#253e43', 2)
    label(root, 752, 519, '1 mm', 11, anchor='middle')
    ET.indent(root)
    ET.ElementTree(root).write(args.output, encoding='utf-8', xml_declaration=True)


if __name__ == '__main__':
    main()
