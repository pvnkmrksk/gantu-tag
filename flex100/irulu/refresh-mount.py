#!/usr/bin/env python3
"""Refresh the scaled plan views and positive-wire detail in the Irulu mount drawing."""
import argparse
import hashlib
from pathlib import Path
import re
import runpy
from xml.etree import ElementTree as ET

import pcbnew as k


HERE = Path(__file__).resolve().parent
checks = runpy.run_path(str(HERE.parent / 'check.py'))
mechanics = runpy.run_path(str(HERE.parents[1] / 'v9' / 'check-mechanics.py'))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--board', type=Path, default=checks['BOARDS']['irulu'])
parser.add_argument('--output', type=Path, default=HERE / 'battery-mount.svg')
args = parser.parse_args()
board = k.LoadBoard(str(args.board))
cut = checks['trim_y'](board, 'irulu')
scale = 25
board_center = board.FindFootprintByReference('BT1').FindPadByNumber('2').GetPosition()
center_x, center_y = checks['xy'](board_center)
wire_x, wire_y = (c + d for c, d in zip((center_x, center_y), mechanics['IRULU_WIRE_OFFSET']))
wire_diameter = mechanics['IRULU_WIRE_DIAMETER']
front = ET.Element('g')


def draw(tag, **attributes):
    return ET.SubElement(front, tag, {key.replace('_', '-'): str(value) for key, value in attributes.items()})


def screen(point, mirror=False):
    x, y = point
    origin = 566 if mirror else 166
    direction = -1 if mirror else 1
    return origin + direction * (x-center_x) * scale, 260 + (y-center_y) * scale


def polyline(points, color, width):
    return draw('polyline', points=' '.join(f'{x:.2f},{y:.2f}' for x,y in points), fill='none',
                stroke=color, stroke_width=width, stroke_linecap='round', stroke_linejoin='round')


def label(x, y, message, style):
    draw('text', x=x, y=y, **{'class':style}).text = message


def circle(radius, fill, stroke, dashed=False):
    draw('circle', cx=566, cy=260, r=round(radius*scale,3), fill=fill, stroke=stroke,
         stroke_width=1.3, stroke_dasharray='4 3' if dashed else 'none')


# Clip the whole, as-fabricated outline to the actual workshop shear line.
outline = checks['body_outline'](board)
trimmed = []
for (x0,y0),(x1,y1) in zip(outline[-1:]+outline[:-1], outline):
    if (y0 < cut) != (y1 < cut):
        trimmed.append((x0 + (cut-y0)*(x1-x0)/(y1-y0), cut))
    if y1 < cut:
        trimmed.append((x1,y1))
for mirror in (False, True):
    points = [screen(p,mirror) for p in trimmed]
    draw('polygon', points=' '.join(f'{x:.2f},{y:.2f}' for x,y in points), fill='#edcf8b',
         stroke='#705c36', stroke_width=2)

# Package body dimensions come from the fitted parts. Pads use their copper geometry.
packages = {
    'U1': (3.0, 3.0), 'Y1': (1.6, 1.2), 'C1': (2.0, 1.25),
    'SW1': (2.0, 1.35),
    **{ref: (1.00, .50) for ref in ('C2', 'C4', 'R1')},
    **{ref: (.60, .30) for ref in ('C3', 'R2', 'R3')},
}
for ref, (width, height) in packages.items():
    fp = board.FindFootprintByReference(ref)
    x, y = screen(checks['xy'](fp.GetPosition()))
    draw('rect', x=f'{x-width*scale/2:.2f}', y=f'{y-height*scale/2:.2f}', width=width*scale,
         height=height*scale, rx=1.4, fill=('#755b38' if ref == 'SW1' else '#59665f'), transform=f'rotate({-fp.GetOrientationDegrees():.1f} {x:.2f} {y:.2f})')

for ref, color, leader, text, position, style in [
    ('AE1','#1c6e99',[(277,222),(343,222)],'31 mm monopole',(262,213),'tiny blue'),
    ('AE2','#537e50',None,'GND · leave bare',(18,347),'tiny'),
    ('BT1','#b8442c',[(232,167),(320,167)],'+ insulated lead',(240,158),'tiny red'),
]:
    pad, = [p for p in board.FindFootprintByReference(ref).Pads()
            if p.GetNumber() == '1' and p.IsOnLayer(k.F_Cu) and p.IsOnLayer(k.F_Mask)]
    contour = pad.GetEffectivePolygon(k.F_Cu).COutline(0)
    points = [screen(checks['xy'](contour.CPoint(i))) for i in range(contour.PointCount())]
    draw('polygon', points=' '.join(f'{x:.2f},{y:.2f}' for x,y in points), fill=color)
    if leader:
        mount_point = (wire_x, wire_y) if ref == 'BT1' else checks['xy'](pad.GetPosition())
        polyline([screen(mount_point), *leader], color, 3)
    label(*position,text,style)

circle(2.55, '#f6e9aa', '#9e8a45')
circle(2.40, 'none', '#9e8a45', dashed=True)
negative = board.FindFootprintByReference('BT1').FindPadByNumber('2')
opening_radius = k.ToMM(negative.GetSizeX()) / 2 + k.ToMM(negative.GetSolderMaskExpansion(k.B_Mask))
circle(opening_radius, 'none', '#647c76', dashed=True)
circle(.45, '#788c88', '#394f4d')

# Preserve the scale between the C1 solder terminal, the via bore and the
# wire contact so the installer can identify the correct end of the oval.
zoom = 80
def detail(xy):
    return 171 + (xy[0]-center_x-1.45)*zoom, 558 + (xy[1]-center_y+2.30)*zoom

cap = board.FindFootprintByReference('C1').FindPadByNumber('1')
positive, = [p for p in board.FindFootprintByReference('BT1').Pads()
             if p.GetNumber() == '1' and p.IsOnLayer(k.F_Cu)]
via, = [t for t in board.GetTracks() if isinstance(t, k.PCB_VIA) and t.GetNetname() == 'VCC'
        and positive.GetEffectiveShape(k.F_Cu).Collide(t.GetEffectiveShape(k.F_Cu), 0)]
polyline([(24, 465), (1136, 465)], '#c9d1ca', 1.3)
label(28, 492, 'Positive wire joint · enlarged', 'label')
for pad, color in ((cap, '#c4a263'), (positive, '#bb693f')):
    contour = pad.GetEffectivePolygon(k.F_Cu).COutline(0)
    points = [detail(checks['xy'](contour.CPoint(i))) for i in range(contour.PointCount())]
    draw('polygon', points=' '.join(f'{x:.2f},{y:.2f}' for x,y in points), fill=color)
label(101, 561, 'C1.1', 'small')
vx, vy = detail(checks['xy'](via.GetPosition()))
draw('circle', cx=vx, cy=vy, r=k.ToMM(via.GetDrillValue())*zoom/2,
     fill='#fcfcf9', stroke='#845432', stroke_width=1)
wx, wy = detail((wire_x, wire_y))
draw('circle', cx=wx, cy=wy, r=wire_diameter*zoom/2,
     fill='#fff2af', stroke='#65381f', stroke_width=1.2)
polyline([(vx, vy-7), (268, 520), (310, 520)], '#866c4c', 1.2)
label(319, 525, 'Ø0.30 via bore', 'small')
polyline([(wx+4, wy+4), (277, 587), (310, 587)], '#a14730', 1.3)
label(319, 592, f'Ø{wire_diameter:.2f} wire contact', 'small red')
label(627, 524, 'Tack the pre-tinned lead at the outer end of the oval.', 'small')
label(627, 552, 'Approach from the rim. Keep the iron off C1.', 'small')
label(627, 580, 'Inspect the joint and strain-relieve the insulated lead.', 'small')

width = max(x for x, _ in trimmed) - min(x for x, _ in trimmed)
height = max(y for _, y in trimmed) - min(y for _, y in trimmed)
crossings = sorted(x for x, y in trimmed if abs(y - cut) < .00001)
neck = crossings[-1] - crossings[0]
dimensions = f'Renata SR416SW  •  {width:.2f} × {height:.2f} mm flex body  •  {neck:.2f} mm breakaway neck'
file = HERE / 'battery-mount.svg'
start, end = '<!-- CAD plan views -->', '<!-- End CAD plan views -->'
above, rest = file.read_text().split(start)
_, below = rest.split(end)
ET.indent(front)
above = re.sub(r'Renata SR416SW[^<]*', dimensions, above)
digest = hashlib.sha256(args.board.read_bytes()).hexdigest()
metadata = f'<metadata id="source-board">{digest}</metadata>'
above = re.sub(r'<metadata id="source-board">[^<]*</metadata>', '', above)
above = above.replace('<title id="title">', metadata + '<title id="title">', 1)
args.output.write_text(above + start + '\n' + ET.tostring(front, encoding='unicode') + '\n' + end + below)
