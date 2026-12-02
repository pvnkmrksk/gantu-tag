#!/usr/bin/env python3
"""Build the combined flex batch panel from the unit boards listed in the config. Run with KiCad 10's Python.

    build-panel.py [panel.json]

Writes <name>.kicad_pcb (+ .kicad_pro) next to the config, then the JLC files under fab/:
Gerbers and drill (zip), BOM.csv, CPL.csv, units.csv. Units keep their own copper; nets and
references get a unit suffix such as U1_IV07. Unfitted parts lose paste and coverlay openings.
"""
import csv
import json
import re
import shutil
import subprocess
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import pcbnew as k

HERE = Path(__file__).resolve().parent
CFG = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'panel.json'
KICAD_CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
MM = k.FromMM


def pt(x, y):
    return k.VECTOR2I(MM(x), MM(y))


def rect(x0, y0, x1, y1):
    s = k.SHAPE_POLY_SET(); s.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        s.Append(MM(x), MM(y))
    return s


def bbox_mm(poly):
    b = poly.BBox()
    return k.ToMM(b.GetLeft()), k.ToMM(b.GetTop()), k.ToMM(b.GetRight()), k.ToMM(b.GetBottom())


def extent_at(poly, y, half=0.05):
    """Left and right outline x at height y (assumes a solid band there)."""
    band = k.SHAPE_POLY_SET(poly)
    band.BooleanIntersection(rect(-500, y - half, 1000, y + half))
    x0, _, x1, _ = bbox_mm(band)
    return x0, x1


def copy_unit(panel, src, dx, dy, tag, drop=()):
    nets = {}

    def net(n):
        name = n.GetNetname()
        if not name:
            return None
        if name not in nets:
            ni = k.NETINFO_ITEM(panel, f'{tag}-{name.lstrip("/")}')
            panel.Add(ni)
            nets[name] = ni
        return nets[name]

    move = k.VECTOR2I(MM(dx), MM(dy))
    outline = k.SHAPE_POLY_SET()
    if not src.GetBoardPolygonOutlines(outline, False) or outline.OutlineCount() != 1:
        raise ValueError(f'{tag}: unit needs one closed outline')
    outline.Move(move)

    def clone(item):
        try:
            n = item.Duplicate()
        except TypeError:  # ZONE takes addToParentGroup
            n = item.Duplicate(False)
        return n.Cast() if hasattr(n, 'Cast') else n

    added = []
    for fp in src.GetFootprints():
        n = k.FOOTPRINT(fp)
        panel.Add(n)
        n.Move(move)
        n.SetReference(f'{fp.GetReference()}_{tag}')
        n.Reference().SetVisible(False)  # unit-suffixed references would crowd the flex legend
        for a, b in zip(fp.Pads(), n.Pads()):
            ni = net(a.GetNet())
            if ni is not None:
                b.SetNet(ni)
        added.append((fp.GetReference(), n))
    for t in src.GetTracks():
        if not isinstance(t, k.PCB_VIA) and t.GetStart() == t.GetEnd():
            continue  # zero-length stubs carry nothing
        n = clone(t)
        panel.Add(n); n.Move(move)
        ni = net(t.GetNet())
        if ni is not None:
            n.SetNet(ni)
    for z in src.Zones():
        n = clone(z)
        panel.Add(n); n.Move(move)
        if not n.GetIsRuleArea():
            n.Outline().BooleanIntersection(outline)  # keep each pour inside its own unit
        ni = net(z.GetNet())
        if ni is not None:
            n.SetNet(ni)
    for d in src.GetDrawings():
        if d.GetLayer() == k.Edge_Cuts or d.GetLayer() in (k.Dwgs_User, k.Cmts_User):
            continue
        if not isinstance(d, (k.PCB_TEXT, k.PCB_SHAPE)):
            continue
        if isinstance(d, k.PCB_TEXT) and d.GetText() in drop:
            continue  # replaced by panel labels or symbols
        n = clone(d)
        panel.Add(n); n.Move(move)
    return outline, added


def add_text(panel, text, layer, x, y, size, thick=None, angle=0, left=False):
    """Board-level silkscreen text. Back-layer text is mirrored so it reads from the back."""
    t = k.PCB_TEXT(panel)
    t.SetText(text); t.SetLayer(k.B_SilkS if layer.startswith('B') else k.F_SilkS)
    t.SetTextSize(k.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(thick or max(0.1, size * 0.15)))
    if layer.startswith('B'):
        t.SetMirrored(True)
    if left:
        t.SetHorizJustify(k.GR_TEXT_H_ALIGN_RIGHT if layer.startswith('B') else k.GR_TEXT_H_ALIGN_LEFT)
    t.SetTextAngleDegrees(angle)
    t.SetPosition(pt(x, y)); panel.Add(t)
    return t


def add_antenna(panel, layer, x, y, size, width=0.1):
    """Antenna mark: inverted triangle on a mast, drawn in silkscreen."""
    h = size / 2
    for (x0, y0), (x1, y1) in (((-h, -h), (h, -h)), ((-h, -h), (0, 0.15 * size)), ((h, -h), (0, 0.15 * size)),
                               ((0, -h), (0, h))):
        ln = k.PCB_SHAPE(panel, k.SHAPE_T_SEGMENT)
        ln.SetLayer(k.B_SilkS if layer.startswith('B') else k.F_SilkS); ln.SetWidth(MM(width))
        ln.SetStart(pt(x + x0, y + y0)); ln.SetEnd(pt(x + x1, y + y1)); panel.Add(ln)


KANNADA = re.compile('[\u0C80-\u0CFF]')
KANNADA_FACE = 'Noto Sans Kannada'


def pad_footprint(panel, name, x, y, kind):
    fp = k.FOOTPRINT(panel)
    fp.SetReference(name); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    fp.SetAttributes(k.FP_EXCLUDE_FROM_POS_FILES | k.FP_EXCLUDE_FROM_BOM | k.FP_BOARD_ONLY)
    p = k.PAD(fp)
    if kind == 'tooling':
        p.SetAttribute(k.PAD_ATTRIB_NPTH); p.SetShape(k.PAD_SHAPE_CIRCLE)
        p.SetSize(k.VECTOR2I(MM(2.0), MM(2.0))); p.SetDrillSize(k.VECTOR2I(MM(2.0), MM(2.0)))
        ls = k.LSET(); ls.AddLayer(k.F_Cu); ls.AddLayer(k.B_Cu); ls.AddLayer(k.F_Mask); ls.AddLayer(k.B_Mask)
        p.SetLayerSet(ls)
    else:  # 1 mm fiducial, 2 mm coverlay opening
        p.SetAttribute(k.PAD_ATTRIB_SMD); p.SetShape(k.PAD_SHAPE_CIRCLE)
        p.SetSize(k.VECTOR2I(MM(1.0), MM(1.0)))
        ls = k.LSET(); ls.AddLayer(k.F_Cu); ls.AddLayer(k.F_Mask)
        p.SetLayerSet(ls); p.SetLocalSolderMaskMargin(MM(0.5))
    fp.Add(p)
    panel.Add(fp)
    fp.SetPosition(pt(x, y))
    return fp


def main():
    cfg = json.loads(CFG.read_text())
    frame, gap, bone, tabw = cfg['frame'], cfg['gap'], cfg['backbone'], cfg['tab']
    fbot = cfg.get('frame_bottom', frame)  # a deeper bottom frame carries the credits and the repository QR
    srcs, size = {}, {}
    for code, d in cfg['designs'].items():
        b = k.LoadBoard(str((CFG.parent / d['pcb']).resolve()))
        srcs[code] = b
        bb = b.GetBoardEdgesBoundingBox()
        size[code] = (k.ToMM(bb.GetLeft()), k.ToMM(bb.GetTop()), k.ToMM(bb.GetWidth()), k.ToMM(bb.GetHeight()))
    if 'grid' in cfg:
        g = cfg['grid']
        rows = [[g['design']] * g['cols'] for _ in range(g['rows'])]
    else:
        rows = cfg['rows']
    gap_x, gap_y, fgap = cfg.get('gap_x', gap), cfg.get('gap_y', gap), cfg.get('frame_gap', gap)
    cell_w = [max(size[c][2] for c in row) for row in rows]
    if cfg.get('uniform_cell'):  # one column pitch for every row, so the grid lines up across designs
        cell_w = [max(cell_w)] * len(rows)
    row_h = [max(size[c][3] for c in row) for row in rows]
    width = 2 * (frame + fgap) + max(len(r) * w + (len(r) - 1) * gap_x for r, w in zip(rows, cell_w))
    height = frame + fbot + 2 * fgap + sum(row_h) + (len(rows) - 1) * (2 * gap_y + bone)
    width, height = round(width + 0.49), round(height + 0.49)
    if 'size' in cfg and [width, height] != cfg['size']:
        raise ValueError(f'panel is {width} x {height} mm, config asks for {cfg["size"]}')

    out_pcb = CFG.parent / f'{cfg["name"]}.kicad_pcb'
    template = CFG.parent / '../irulu-v1/irulu_v1_flex.kicad_pcb'
    panel = k.NewBoard(str(out_pcb))
    rules_board = k.LoadBoard(str((CFG.parent / '../irulu-motion/irulu_motion_flex.kicad_pcb').resolve()))
    panel.SetDesignSettings(rules_board.GetDesignSettings())  # flex rules before any fill
    panel.GetDesignSettings().SetBoardThickness(MM(0.116))
    panel.SetCopperLayerCount(2)

    material = rect(0, 0, width, height)
    material.BooleanSubtract(rect(frame, frame, width - frame, height - fbot))
    units, local_fids = [], []
    y = frame + fgap
    counters = defaultdict(int)
    for r, (row, cw, rh) in enumerate(zip(rows, cell_w, row_h)):
        row_w = len(row) * cw + (len(row) - 1) * gap_x
        x = (width - row_w) / 2
        outlines = []
        for code in row:
            counters[code] += 1
            tag = f'{code}{counters[code]:02d}'
            sx0, sy0, sw, sh = size[code]
            dx = x + (cw - sw) / 2 - sx0
            dy = y - sy0
            outline, added = copy_unit(panel, srcs[code], dx, dy, tag, set(cfg['designs'][code].get('drop_texts', [])))
            material.BooleanAdd(outline)
            n = len(units) + 1  # panel position, printed on the tag
            for lab in cfg['designs'][code].get('labels', []):
                add_text(panel, lab['text'].format(n=n, tag=tag), lab['layer'], lab['at'][0] + dx, lab['at'][1] + dy,
                         lab['size'], lab.get('thickness'), lab.get('angle', 0))
            for sym in cfg['designs'][code].get('symbols', []):
                add_antenna(panel, sym['layer'], sym['at'][0] + dx, sym['at'][1] + dy, sym['size'])
            outlines.append((code, tag, outline, added))
            units.append(dict(tag=tag, design=code, row=r + 1, index=len(units) + 1, x=x + cw / 2, y=y + sh / 2, added=added))
            x += cw + gap_x
        # vertical tabs to the frame or backbones above and below
        top_anchor = frame if r == 0 else y - gap_y
        bot_anchor = height - fbot if r == len(rows) - 1 else y + rh + gap_y
        for code, tag, outline, added in outlines:
            x0, y0, x1, y1 = bbox_mm(outline)
            for f in cfg['designs'][code]['tabs']['top']:
                cx = x0 + f * (x1 - x0)
                material.BooleanAdd(rect(cx - tabw / 2, top_anchor - 0.3, cx + tabw / 2, y0 + 0.3))
            for f in cfg['designs'][code]['tabs']['bottom']:
                cx = x0 + f * (x1 - x0)
                material.BooleanAdd(rect(cx - tabw / 2, y1 - 0.3, cx + tabw / 2, bot_anchor + 0.3))
            band_y = top_anchor - (bone / 2 if r > 0 else frame / 2)
            local_fids.append((x0 + (x1 - x0) / 2 + 2.2, band_y))
            above = cfg['designs'][code].get('above')
            if above:  # design name on the frame or backbone above each tag, left of its top tab
                n_unit = next(u['index'] for u in units if u['tag'] == tag)
                add_text(panel, above['text'].format(n=n_unit, tag=tag), 'F.SilkS', x0 + (x1 - x0) / 2 + above.get('dx', -4.4),
                         band_y, above['size'], above.get('thickness'))
        # side tabs between neighbours and, when close, to the frame
        for i, (code, tag, outline, added) in enumerate(outlines):
            x0, y0, x1, y1 = bbox_mm(outline)
            for f in cfg['designs'][code]['tabs']['sides_at']:
                ty = y0 + f * (y1 - y0)
                lx, rx = extent_at(outline, ty)
                if i + 1 < len(outlines):
                    nlx, _ = extent_at(outlines[i + 1][2], ty)
                    material.BooleanAdd(rect(rx - 0.3, ty - tabw / 2, nlx + 0.3, ty + tabw / 2))
                if i == 0 and lx - frame <= fgap + 0.6:
                    material.BooleanAdd(rect(frame - 0.3, ty - tabw / 2, lx + 0.3, ty + tabw / 2))
                if i == len(outlines) - 1 and width - frame - rx <= fgap + 0.6:
                    material.BooleanAdd(rect(rx - 0.3, ty - tabw / 2, width - frame + 0.3, ty + tabw / 2))
        if r < len(rows) - 1:
            material.BooleanAdd(rect(frame - 0.3, y + rh + gap_y, width - frame + 0.3, y + rh + gap_y + bone))
        y += rh + 2 * gap_y + bone

    material.Simplify()
    for i in range(material.OutlineCount()):
        chains = [material.COutline(i)] + [material.CHole(i, h) for h in range(material.HoleCount(i))]
        for chain in chains:
            s = k.SHAPE_POLY_SET(); s.AddOutline(chain)
            e = k.PCB_SHAPE(panel, k.SHAPE_T_POLY); e.SetLayer(k.Edge_Cuts); e.SetWidth(MM(0.05)); e.SetFilled(False)
            e.SetPolyShape(s); panel.Add(e)

    # tooling holes, global fiducials (one offset), local fiducials per unit, label
    if cfg.get('tooling_holes', True):  # off when JLC adds the assembly rails, holes and global fiducials
        for i, (x, y) in enumerate(((2.5, 2.5), (width - 2.5, 2.5), (2.5, height - 2.5), (width - 2.5, height - 2.5))):
            pad_footprint(panel, f'H{i + 1}', x, y, 'tooling')
    if cfg.get('global_fiducials', True):
        for i, (x, y) in enumerate(((3.85, 12.0), (width - 3.85, 12.0), (3.85, height - 18.0))):  # side rails; third offset
            pad_footprint(panel, f'FID{i + 1}', x, y, 'fiducial')
    for i, (x, y) in enumerate(local_fids):
        pad_footprint(panel, f'LF{i + 1}', x, y, 'fiducial')
    credits = cfg.get('credits')
    if credits:  # repository QR at the left of the bottom frame, text lines beside it
        qs = credits['qr_size']
        q = k.PCB_BARCODE(panel)
        q.SetText(credits['qr']); q.SetKind(k.BARCODE_T_QR_CODE); q.SetErrorCorrection(k.BARCODE_ECC_T_M)
        q.SetLayer(k.F_SilkS); q.SetWidth(MM(qs)); q.SetHeight(MM(qs)); q.SetShowText(False)
        q.SetPosition(pt(frame / 2 + 0.6 + qs / 2, height - fbot / 2)); panel.Add(q)
        tx = frame / 2 + 0.6 + qs + 1.5
        for line in credits['lines']:
            add_text(panel, line['text'].format(name=cfg['name'], width=width, height=height, units=len(units)),
                     'F.SilkS', tx, height - fbot + line['y'], line['size'], line.get('thickness'), left=True)
    else:
        ls = min(1.2, frame - 1.0)
        add_text(panel, f'{cfg["name"]}  {width}x{height} mm  {len(units)} tags per panel', 'F.SilkS',
                 width / 2, height - frame / 2, ls)

    # optional parts fitted on a few units only: the rest keep identical copper and coverlay, lose paste
    optional = set()
    if cfg.get('optional'):
        fit = set(cfg['optional']['fit_units'])
        for u in units:
            u['optional_fitted'] = u['index'] in fit if u['design'] == cfg['optional'].get('design', u['design']) else None
            for ref, fp in u['added']:
                if ref in cfg['optional']['refs'] and u['index'] not in fit \
                        and u['design'] == cfg['optional'].get('design', u['design']):
                    fp.SetDNP(True); fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
                    for pad in fp.Pads():
                        ls = pad.GetLayerSet(); ls.RemoveLayer(k.F_Paste); pad.SetLayerSet(ls)
                    optional.add(fp.GetReference())
    # supervisor split across the two in-stock reel codes; parts unfitted in the design lose paste and openings
    split = list(cfg.get('supervisor_split', {}).items())
    u2 = sorted((n for u in units for ref, n in u['added'] if ref == 'U2'), key=lambda f: f.GetReference())
    order = []
    for code, info in split:
        order += [(code, info['value'])] * info['per_panel']
    if split and len(order) != len(u2):
        raise ValueError(f'supervisor split covers {len(order)} of {len(u2)} U2 placements')
    design_rank = {c: i for i, c in enumerate(cfg['designs'])}  # first-listed design takes the first reel code
    for fp, (code, value) in zip(sorted(u2, key=lambda f: (design_rank[f.GetReference().rsplit('_', 1)[1][:2]], f.GetReference())), order):
        fp.SetField('LCSC', code); fp.SetValue(value)
    for fp in panel.GetFootprints():
        if fp.IsDNP() and fp.GetReference() not in optional:
            for p in fp.Pads():
                ls = p.GetLayerSet(); ls.RemoveLayer(k.F_Paste); ls.RemoveLayer(k.F_Mask); p.SetLayerSet(ls)

    panel.GetDesignSettings().SetAuxOrigin(pt(0, height))
    panel.BuildConnectivity()
    k.ZONE_FILLER(panel).Fill(panel.Zones())
    panel.Save(str(out_pcb))
    # flex design rules (0.10 mm clearance, 0.30 mm copper to edge, 0.1 mm microvias) from the motion board
    pro = json.loads((CFG.parent / '../irulu-motion/irulu_motion_flex.kicad_pro').resolve().read_text())
    pro['meta']['filename'] = out_pcb.with_suffix('.kicad_pro').name
    pro['sheets'] = []
    pro.setdefault('schematic', {})['top_level_sheets'] = []
    out_pcb.with_suffix('.kicad_pro').write_text(json.dumps(pro, indent=2))
    # copy the flex stackup block from the template so Gerbers carry the right job file
    src = template.resolve().read_text()
    block = re.search(r'\n\t\t\(stackup\n.*?\n\t\t\)\n', src, re.S).group(0)
    text = out_pcb.read_text()

    def kannada_face(m):  # name the outline font on every text that holds Kannada
        body = m.group(0)
        return body if '(face ' in body else body.replace('(font', f'(font\n\t\t\t\t(face "{KANNADA_FACE}")', 1)
    text = re.sub(r'\(gr_text "[^"]*[\u0C80-\u0CFF][^"]*".*?\(font', kannada_face, text, flags=re.S)
    text = re.sub(r'\n\t\t\(stackup\n.*?\n\t\t\)\n', lambda _: block, text, count=1, flags=re.S) \
        if re.search(r'\n\t\t\(stackup\n', text) else text.replace('\n\t(setup\n', '\n\t(setup' + block.rstrip('\n') + '\n', 1)
    out_pcb.write_text(text)
    # refill every pour from the saved file so the 0.30 mm laser-edge rule applies, then save
    subprocess.run([KICAD_CLI, 'pcb', 'drc', '--refill-zones', '--save-board', '-o', str(CFG.parent / '.drc-refill.rpt'),
                    str(out_pcb)], check=False, capture_output=True)
    (CFG.parent / '.drc-refill.rpt').unlink(missing_ok=True)

    # JLC assembly files: KiCad orientation, origin at the panel's lower-left corner, y up
    fab = CFG.parent / 'fab' / cfg['name']
    if fab.exists():
        shutil.rmtree(fab)
    fab.mkdir(parents=True)
    board = k.LoadBoard(str(out_pcb))
    ox, oy = 0.0, float(height)
    cpl_offsets = cfg.get('cpl_rotation_offsets', {})
    bom, cpl = defaultdict(list), []
    for fp in board.GetFootprints():
        if fp.IsDNP() or fp.IsExcludedFromPosFiles() or fp.IsExcludedFromBOM():
            continue
        lcsc = fp.GetFieldText('LCSC') if fp.HasField('LCSC') else ''
        if not lcsc:
            raise ValueError(f'{fp.GetReference()} has no LCSC code')
        pos = fp.GetPosition()
        rot = (fp.GetOrientationDegrees() + float(cpl_offsets.get(lcsc, 0.0))) % 360
        cpl.append([fp.GetReference(), f'{k.ToMM(pos.x) - ox:.3f}', f'{oy - k.ToMM(pos.y):.3f}', 'T',
                    f'{rot:.1f}'])
        bom[(fp.GetValue(), fp.GetFPIDAsString().split(':')[-1], lcsc)].append(fp.GetReference())
    with open(fab / 'CPL.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        w.writerows(sorted(cpl))
    with open(fab / 'BOM.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC'])
        for (value, footprint, lcsc), refs in sorted(bom.items(), key=lambda kv: kv[0][2]):
            w.writerow([value, ','.join(sorted(refs)), footprint, lcsc])
    with open(fab / 'units.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['Unit', 'Design', 'Row', 'Centre X', 'Centre Y (up)', 'Optional parts fitted', 'Description'])
        for u in units:
            w.writerow([u['tag'], u['design'], u['row'], f'{u["x"]:.2f}', f'{height - u["y"]:.2f}',
                        'yes' if u.get('optional_fitted') else ('no' if cfg.get('optional') else '-'),
                        cfg['designs'][u['design']]['label']])

    gerb = fab / 'gerbers'
    gerb.mkdir()
    layers = 'F.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'
    subprocess.run([KICAD_CLI, 'pcb', 'export', 'gerbers', '--layers', layers, '--use-drill-file-origin',
                    '--subtract-soldermask', '-o', str(gerb), str(out_pcb)], check=True, capture_output=True)
    subprocess.run([KICAD_CLI, 'pcb', 'export', 'drill', '--drill-origin', 'plot', '--excellon-separate-th',
                    '--generate-map', '--map-format', 'gerberx2', '-o', str(gerb) + '/', str(out_pcb)],
                   check=True, capture_output=True)
    with zipfile.ZipFile(fab / f'{cfg["name"]}_gerbers.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(gerb.iterdir()):
            z.write(p, p.name)

    per = defaultdict(int)
    for u in units:
        per[u['design']] += 1
    total = {c: n * cfg['panels'] for c, n in per.items()}
    print(f'panel {width} x {height} mm, {len(units)} units:', dict(per), '| order', cfg['panels'], 'panels:', total)
    print('BOM lines', len(bom), '| placements per panel', len(cpl))


if __name__ == '__main__':
    main()
