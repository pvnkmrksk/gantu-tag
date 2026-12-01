#!/usr/bin/env python3
"""Give an Irulu flex board the fold-under positive tongue. Run with KiCad's Python.

    add-fold-tab.py BOARD.kicad_pcb [--stackup FROM.kicad_pcb]

The 337 negative cap stays on the rear 2.60 mm land at BT1. The old rear rim pad and any
front positive wire land are removed. A 1.40 mm tongue leaves the rim at 12 o'clock; a rear
VCC trace runs from the existing VCC via under C1 to a contact at the tongue tip. Folded twice
round the cell edge, the tip lands on the cell's + face.
"""
import argparse
import re
from pathlib import Path

import pcbnew as k

MM = k.FromMM
TAB_X = (-0.70, 0.70)       # relative to the cell axis
TAB_TIP = -8.85             # tongue end, 5.25 mm beyond the 3.60 mm rim
TAB_ROOT = -3.20            # overlap into the disc before the union
VCC_VIA = (1.95, -2.30)     # existing via under C1.1 on both boards
ROUND = 0.30                # fillet at the tongue root


def pt(x, y):
    return k.VECTOR2I(MM(x), MM(y))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('--stackup', type=Path, help='copy the setup/stackup block from this flex board')
    args = parser.parse_args()
    b = k.LoadBoard(str(args.board))
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    old = fps['BT1']
    cx, cy = k.ToMM(old.GetPosition().x), k.ToMM(old.GetPosition().y)
    if old.GetOrientationDegrees() != 0:
        raise ValueError('expected BT1 at 0 degrees')
    drawings = list(b.GetDrawings())
    tracks = list(b.GetTracks())
    zones = list(b.Zones())

    # stale positive copper: the rear rim pad trace and any front wire-land keepouts
    old_rear = [p.GetPosition() for p in old.Pads() if p.GetNumber() == '1' and p.IsOnLayer(k.B_Cu)]
    stale_tracks = [t for t in tracks if not isinstance(t, k.PCB_VIA) and t.GetNetname() == 'VCC'
                    and any(t.GetStart() == q or t.GetEnd() == q for q in old_rear)]
    stale_zones = [z for z in zones if z.GetZoneName().startswith('Positive wire')]
    stale_text = [d for d in drawings if isinstance(d, k.PCB_TEXT) and d.GetLayer() == k.B_SilkS and d.GetText() == '+']
    edges = [d for d in drawings if d.GetLayer() == k.Edge_Cuts]

    # new cell footprint with the tongue contacts
    new = k.FootprintLoad(str(args.board.parent / 'insect_tag.pretty'), 'Cell_337_NegPad2mm_FoldTab')
    new.SetFPID(k.LIB_ID('insect_tag', 'Cell_337_NegPad2mm_FoldTab'))
    new.SetReference('BT1')
    new.SetValue(old.GetValue())
    new.SetPath(old.GetPath())
    new.SetSheetname(old.GetSheetname())
    new.SetSheetfile(old.GetSheetfile())
    new.SetExcludedFromBOM(True)
    new.SetExcludedFromPosFiles(True)
    for f in old.GetFields():
        if f.GetName() not in ('Reference', 'Value', 'Footprint', 'Datasheet', 'Description') and not new.HasField(f.GetName()):
            new.SetField(f.GetName(), f.GetText())
            new.GetField(f.GetName()).SetVisible(False)
    new.SetPosition(old.GetPosition())
    nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
    b.Add(new)
    for p in new.Pads():
        p.SetNet(nets[p.GetNumber()])

    # rear VCC trace from the C1 via out along the tongue
    vcc = nets['1']
    path = [(cx + VCC_VIA[0], cy + VCC_VIA[1]), (cx, cy - 3.25), (cx, cy - 7.90)]
    for a, c in zip(path, path[1:]):
        t = k.PCB_TRACK(b)
        t.SetLayer(k.B_Cu); t.SetWidth(MM(0.25)); t.SetNet(vcc)
        t.SetStart(pt(*a)); t.SetEnd(pt(*c)); b.Add(t)

    # outline: union the tongue with the board, then close to fillet the root
    outline = k.SHAPE_POLY_SET()
    if not b.GetBoardPolygonOutlines(outline, False) or outline.OutlineCount() != 1:
        raise ValueError('need one closed outline')
    tab = k.SHAPE_POLY_SET(); tab.NewOutline()
    for x, y in ((TAB_X[0], TAB_ROOT), (TAB_X[1], TAB_ROOT), (TAB_X[1], TAB_TIP), (TAB_X[0], TAB_TIP)):
        tab.Append(MM(cx + x), MM(cy + y))
    outline.BooleanAdd(tab)
    outline.Inflate(MM(ROUND), k.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.002))
    outline.Deflate(MM(ROUND), k.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.002))
    outline.Simplify()
    shape = k.PCB_SHAPE(b, k.SHAPE_T_POLY)
    shape.SetLayer(k.Edge_Cuts); shape.SetWidth(MM(0.05)); shape.SetFilled(False)
    shape.SetPolyShape(outline); b.Add(shape)

    # panel bridge at the tongue tip instead of the old top-rim tab
    if 'KT1' in fps:
        fps['KT1'].SetPosition(pt(cx, cy + TAB_TIP)); fps['KT1'].SetOrientationDegrees(-90)

    for item in stale_tracks + stale_text + edges:
        b.Delete(item)
    for z in stale_zones:
        b.Delete(z)
    b.Delete(old)
    b.GetDesignSettings().SetBoardThickness(MM(0.116))
    k.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(str(args.board))
    print(f'{args.board.name}: removed {len(stale_tracks)} stale tracks, {len(stale_zones)} keepouts, '
          f'{len(stale_text)} rear + marks; tongue {TAB_X[1]-TAB_X[0]:.2f} x {-(TAB_TIP+3.6):.2f} mm')

    if args.stackup:
        src = args.stackup.read_text()
        block = re.search(r'\n\t\t\(stackup\n.*?\n\t\t\)\n', src, re.S)
        dst = args.board.read_text()
        if block is None:
            raise ValueError('no stackup in source')
        if re.search(r'\n\t\t\(stackup\n', dst):
            dst = re.sub(r'\n\t\t\(stackup\n.*?\n\t\t\)\n', lambda _: block.group(0), dst, count=1, flags=re.S)
        else:
            dst = dst.replace('\n\t(setup\n', '\n\t(setup' + block.group(0).rstrip('\n') + '\n', 1)
        args.board.write_text(dst)
        print('stackup copied from', args.stackup.name)


if __name__ == '__main__':
    main()
