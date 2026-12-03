#!/usr/bin/env python3
"""Build the combined flex batch panel from the unit boards listed in the config. Run with KiCad 10's Python.

    build-panel.py [panel.json]

Supports both standard flat rows (`rows`) and interleaved nested-pair bands (`bands`, where a
0-degree row and a 180-degree rotated partner row share a horizontal band so their 30.5 mm flex
antenna tails interleave cleanly inside the opposite row's inter-column gaps and anchor to the
far horizontal backbone with laser-cut snip-tabs).

Writes <name>.kicad_pcb (+ .kicad_pro) next to the config, then the JLC files under fab/:
Gerbers and drill (zip), BOM.csv, CPL.csv, units.csv.
"""
import csv
import json
import math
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


def strip_poly(x0, y0, x1, y1, w):
    """Axis-arbitrary strip of width w connecting (x0, y0) to (x1, y1)."""
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    nx, ny = -dy / length * (w / 2.0), dx / length * (w / 2.0)
    s = k.SHAPE_POLY_SET(); s.NewOutline()
    for x, y in ((x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)):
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


def copy_unit(panel, src, dx, dy, tag, drop=(), angle=0.0, pivot_mm=None):
    """Copy a unit board into `panel`, optionally rotating by `angle` degrees around `pivot_mm` before shifting by (dx, dy)."""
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
    rot_ang = k.EDA_ANGLE(angle, k.DEGREES_T) if angle else None
    pivot_pt = pt(*pivot_mm) if (angle and pivot_mm is not None) else None

    outline = k.SHAPE_POLY_SET()
    if not src.GetBoardPolygonOutlines(outline, False) or outline.OutlineCount() != 1:
        raise ValueError(f'{tag}: unit needs one closed outline')
    if rot_ang is not None:
        outline.Rotate(rot_ang, pivot_pt)
    outline.Move(move)

    def clone(item):
        try:
            n = item.Duplicate()
        except TypeError:
            n = item.Duplicate(False)
        return n.Cast() if hasattr(n, 'Cast') else n

    def xform(item):
        if rot_ang is not None:
            item.Rotate(pivot_pt, rot_ang)
        item.Move(move)

    added = []
    for fp in src.GetFootprints():
        n = k.FOOTPRINT(fp)
        panel.Add(n)
        xform(n)
        n.SetReference(f'{fp.GetReference()}_{tag}')
        n.Reference().SetVisible(False)
        for a, b in zip(fp.Pads(), n.Pads()):
            ni = net(a.GetNet())
            if ni is not None:
                b.SetNet(ni)
        added.append((fp.GetReference(), n))
    for t in src.GetTracks():
        if not isinstance(t, k.PCB_VIA) and t.GetStart() == t.GetEnd():
            continue
        n = clone(t)
        panel.Add(n)
        xform(n)
        ni = net(t.GetNet())
        if ni is not None:
            n.SetNet(ni)
    for z in src.Zones():
        n = clone(z)
        panel.Add(n)
        xform(n)
        if not n.GetIsRuleArea():
            n.Outline().BooleanIntersection(outline)
        ni = net(z.GetNet())
        if ni is not None:
            n.SetNet(ni)
    for d in src.GetDrawings():
        if d.GetLayer() == k.Edge_Cuts or d.GetLayer() in (k.Dwgs_User, k.Cmts_User):
            continue
        if not isinstance(d, (k.PCB_TEXT, k.PCB_SHAPE)):
            continue
        if isinstance(d, k.PCB_TEXT) and d.GetText() in drop:
            continue
        n = clone(d)
        panel.Add(n)
        xform(n)
    return outline, added


def xform_point(x, y, dx, dy, angle=0.0, pivot_mm=None):
    if angle and pivot_mm is not None:
        px, py = pivot_mm
        if abs(angle % 360 - 180) < 1e-3:
            x, y = 2 * px - x, 2 * py - y
    return x + dx, y + dy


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


def add_antenna(panel, layer, x, y, size, width=0.1, angle=0.0):
    """Antenna mark: inverted triangle on a mast, drawn in silkscreen."""
    h = size / 2
    s = -1.0 if abs(angle % 360 - 180) < 1e-3 else 1.0
    for (x0, y0), (x1, y1) in (((-h, -h), (h, -h)), ((-h, -h), (0, 0.15 * size)), ((h, -h), (0, 0.15 * size)),
                               ((0, -h), (0, h))):
        ln = k.PCB_SHAPE(panel, k.SHAPE_T_SEGMENT)
        ln.SetLayer(k.B_SilkS if layer.startswith('B') else k.F_SilkS); ln.SetWidth(MM(width))
        ln.SetStart(pt(x + s * x0, y + s * y0)); ln.SetEnd(pt(x + s * x1, y + s * y1)); panel.Add(ln)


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


def place_band_unit(panel, material, srcs, size, cfg, code, tag, index, row_num, x_left, y_top, angle=0.0):
    sx0, sy0, sw, sh = size[code]
    pivot = (sx0 + sw / 2.0, sy0 + sh / 2.0)
    dx = x_left - sx0
    dy = y_top - sy0
    outline, added = copy_unit(panel, srcs[code], dx, dy, tag,
                               set(cfg['designs'][code].get('drop_texts', [])),
                               angle=angle, pivot_mm=pivot)
    material.BooleanAdd(outline)
    for lab in cfg['designs'][code].get('labels', []):
        lx, ly = xform_point(lab['at'][0], lab['at'][1], dx, dy, angle=angle, pivot_mm=pivot)
        la = (lab.get('angle', 0) + angle) % 360
        add_text(panel, lab['text'].format(n=index, tag=tag), lab['layer'], lx, ly,
                 lab['size'], lab.get('thickness'), la)
    for sym in cfg['designs'][code].get('symbols', []):
        sx, sy = xform_point(sym['at'][0], sym['at'][1], dx, dy, angle=angle, pivot_mm=pivot)
        add_antenna(panel, sym['layer'], sx, sy, sym['size'], angle=angle)
    x0, y0, x1, y1 = bbox_mm(outline)
    return dict(code=code, tag=tag, index=index, row=row_num, angle=angle,
                dx=dx, dy=dy, pivot=pivot, outline=outline, added=added,
                x=(x0 + x1) / 2.0, y=(y0 + y1) / 2.0)


def anchor_tabs_to_backbones(material, u, cfg, top_anchor, bot_anchor, default_tabw):
    """Connect each unit's top and bottom anchor points to the band's top/bottom backbones."""
    dcfg = cfg['designs'][u['code']]
    x0, y0, x1, y1 = bbox_mm(u['outline'])
    # Explicit anchor X coordinates in source board space (cleanly handles off-center tails!)
    anchors = dcfg.get('anchors')
    if anchors:
        # Each anchor entry: {"side": "top"|"bottom", "x": src_x, "y": src_y, "w": tab_width}
        for a in anchors:
            ax, ay = xform_point(a['x'], a['y'], u['dx'], u['dy'], angle=u['angle'], pivot_mm=u['pivot'])
            tw = a.get('w', default_tabw)
            side = a['side']
            if abs(u['angle'] % 360 - 180) < 1e-3:
                side = 'bottom' if side == 'top' else 'top'
            if side == 'top':
                material.BooleanAdd(rect(ax - tw / 2.0, top_anchor - 0.3, ax + tw / 2.0, ay + 0.35))
            else:
                material.BooleanAdd(rect(ax - tw / 2.0, ay - 0.35, ax + tw / 2.0, bot_anchor + 0.3))
    else:
        for f in dcfg['tabs']['top']:
            cx = x0 + (1.0 - f if u['angle'] else f) * (x1 - x0)
            material.BooleanAdd(rect(cx - default_tabw / 2.0, top_anchor - 0.3, cx + default_tabw / 2.0, y0 + 0.3))
        for f in dcfg['tabs']['bottom']:
            cx = x0 + (1.0 - f if u['angle'] else f)
            material.BooleanAdd(rect(cx - default_tabw / 2.0, y1 - 0.3, cx + default_tabw / 2.0, bot_anchor + 0.3))


def main():
    cfg = json.loads(CFG.read_text())
    frame, gap, bone, tabw = cfg['frame'], cfg['gap'], cfg['backbone'], cfg['tab']
    fbot = cfg.get('frame_bottom', frame)
    srcs, size = {}, {}
    for code, d in cfg['designs'].items():
        b = k.LoadBoard(str((CFG.parent / d['pcb']).resolve()))
        srcs[code] = b
        bb = b.GetBoardEdgesBoundingBox()
        size[code] = (k.ToMM(bb.GetLeft()), k.ToMM(bb.GetTop()), k.ToMM(bb.GetWidth()), k.ToMM(bb.GetHeight()))

    gap_y = cfg.get('gap_y', gap)
    fgap = cfg.get('frame_gap', gap)

    if 'bands' in cfg:
        bands = cfg['bands']
        width, height = cfg['size']
    else:
        bands = None
        if 'grid' in cfg:
            g = cfg['grid']
            rows = [[g['design']] * g['cols'] for _ in range(g['rows'])]
        else:
            rows = cfg['rows']
        gap_x = cfg.get('gap_x', gap)
        cell_w = [max(size[c][2] for c in row) for row in rows]
        if cfg.get('uniform_cell'):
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
    panel.SetDesignSettings(rules_board.GetDesignSettings())
    panel.GetDesignSettings().SetBoardThickness(MM(0.116))
    panel.SetCopperLayerCount(2)

    material = rect(0, 0, width, height)
    material.BooleanSubtract(rect(frame, frame, width - frame, height - fbot))
    units, local_fids = [], []
    counters = defaultdict(int)

    if bands is not None:
        pitch_x = cfg['pitch_x']
        y = frame + fgap
        row_counter = 0
        for b_idx, band in enumerate(bands):
            bh = band['height']
            top_anchor = frame if b_idx == 0 else y - gap_y
            bot_anchor = height - fbot if b_idx == len(bands) - 1 else y + bh + gap_y
            top_band_y = top_anchor - (bone / 2.0 if b_idx > 0 else frame / 2.0)
            bot_band_y = bot_anchor + (bone / 2.0 if b_idx < len(bands) - 1 else fbot / 2.0)

            band_rows = band['rows']
            # Center the whole band horizontally inside [frame + fgap, width - frame - fgap]
            x_min_rel, x_max_rel = 1e9, -1e9
            for br in band_rows:
                shx = br.get('shift_x', 0.0)
                for col_i, code in enumerate(br['units']):
                    sw = size[code][2]
                    x_min_rel = min(x_min_rel, col_i * pitch_x + shx)
                    x_max_rel = max(x_max_rel, col_i * pitch_x + shx + sw)
            x_base = (width - (x_max_rel - x_min_rel)) / 2.0 - x_min_rel

            placed_by_row = []
            # Track whether this band's bottom backbone is shared with the next band's top row
            bot_shared = (b_idx < len(bands) - 1)
            top_shared = (b_idx > 0 and any(r.get('align') == 'bottom' for r in bands[b_idx - 1]['rows']))
            fit_set = set(cfg.get('optional', {}).get('fit_units', []))
            for br in band_rows:
                row_counter += 1
                ang = float(br.get('angle', 0.0))
                align = br.get('align', 'top')
                shx = float(br.get('shift_x', 0.0))
                row_placed = []
                for col_i, code in enumerate(br['units']):
                    counters[code] += 1
                    tag = f'{code}{counters[code]:02d}'
                    idx = len(units) + 1
                    _, _, sw, sh = size[code]
                    xl = x_base + col_i * pitch_x + shx
                    yt = y if align == 'top' else (y + bh - sh)
                    u = place_band_unit(panel, material, srcs, size, cfg, code, tag, idx, row_counter, xl, yt, angle=ang)
                    anchor_tabs_to_backbones(material, u, cfg, top_anchor, bot_anchor, tabw)
                    row_placed.append(u)
                    units.append(u)
                    # Local fiducial & silkscreen label on the nearest backbone, cleanly staggered when shared
                    des_cfg = cfg['designs'][code]
                    above = des_cfg.get('above_fitted') if (idx in fit_set and des_cfg.get('above_fitted')) else des_cfg.get('above')
                    label_on_bottom = (align == 'bottom')
                    lbl_y = bot_band_y if label_on_bottom else top_band_y
                    if not label_on_bottom:
                        # Top-aligned row owns this backbone's local fiducial (placed to the right of its label)
                        fid_x = u['x'] + (4.8 if pitch_x >= 13.5 else 4.4)
                        if frame + 1.5 < fid_x < width - frame - 1.5:
                            local_fids.append((fid_x, lbl_y))
                        if above:
                            ty_lbl = lbl_y + (0.85 if top_shared else 0.0)
                            sz_lbl = 0.85 if top_shared else above['size']
                            add_text(panel, above['text'].format(n=idx, tag=tag), 'F.SilkS',
                                     u['x'] - 1.6, ty_lbl, sz_lbl, above.get('thickness'))
                    elif bot_shared:
                        # Bottom-aligned row places its label on the upper half of the shared bottom backbone
                        if above:
                            lx_bot = u['x'] - (3.6 if shx > 0 else 1.2)
                            add_text(panel, above['text'].format(n=idx, tag=tag), 'F.SilkS',
                                     lx_bot, lbl_y - 0.85, 0.85, above.get('thickness'))
                    elif fbot >= 10.0 and above:
                        # Final bottom-aligned row prints cleanly along the top strip of the bottom frame
                        add_text(panel, above['text'].format(n=idx, tag=tag), 'F.SilkS',
                                 u['x'], bot_anchor + 1.35, 0.85, above.get('thickness'))
                placed_by_row.append((br, row_placed))

            # Optional partner-to-partner snip-tabs linking opposing rows inside a symmetric paired band
            if len(placed_by_row) == 2 and band.get('pair_links'):
                row0_units = placed_by_row[0][1]
                row1_units = placed_by_row[1][1]
                for link in band['pair_links']:
                    lw = float(link.get('w', tabw))
                    mode = link.get('mode', 'segment')
                    for u0, u1 in zip(row0_units, row1_units):
                        if mode == 'vertical_overlap':
                            xa0, ya0 = xform_point(link['x_range'][0], link['y'], u0['dx'], u0['dy'], u0['angle'], u0['pivot'])
                            xb0, _ = xform_point(link['x_range'][1], link['y'], u0['dx'], u0['dy'], u0['angle'], u0['pivot'])
                            xa1, ya1 = xform_point(link['x_range'][0], link['y'], u1['dx'], u1['dy'], u1['angle'], u1['pivot'])
                            xb1, _ = xform_point(link['x_range'][1], link['y'], u1['dx'], u1['dy'], u1['angle'], u1['pivot'])
                            ov0 = max(min(xa0, xb0), min(xa1, xb1))
                            ov1 = min(max(xa0, xb0), max(xa1, xb1))
                            if ov1 - ov0 < lw:
                                raise ValueError(f'pair_link overlap too narrow between {u0["tag"]} and {u1["tag"]}: {ov1 - ov0:.2f} mm')
                            xm = (ov0 + ov1) / 2.0
                            ylo, yhi = min(ya0, ya1), max(ya0, ya1)
                            material.BooleanAdd(rect(xm - lw / 2.0, ylo - 0.35, xm + lw / 2.0, yhi + 0.35))
                        else:
                            p0 = xform_point(link['at'][0], link['at'][1], u0['dx'], u0['dy'], u0['angle'], u0['pivot'])
                            p1 = xform_point(link['at'][0], link['at'][1], u1['dx'], u1['dy'], u1['angle'], u1['pivot'])
                            material.BooleanAdd(strip_poly(p0[0], p0[1], p1[0], p1[1], lw))

            # Optional horizontal side tabs on standalone (non-interleaved) rows for extra SMT flatness
            if len(placed_by_row) == 1:
                br, row_placed = placed_by_row[0]
                for ty_rel in br.get('side_tabs_y', []):
                    ty = y + ty_rel
                    for i, u in enumerate(row_placed):
                        lx, rx = extent_at(u['outline'], ty)
                        if i + 1 < len(row_placed):
                            nlx, _ = extent_at(row_placed[i + 1]['outline'], ty)
                            material.BooleanAdd(rect(rx - 0.3, ty - tabw / 2.0, nlx + 0.3, ty + tabw / 2.0))
                        if i == 0:
                            material.BooleanAdd(rect(frame - 0.3, ty - tabw / 2.0, lx + 0.3, ty + tabw / 2.0))
                        if i == len(row_placed) - 1:
                            material.BooleanAdd(rect(rx - 0.3, ty - tabw / 2.0, width - frame + 0.3, ty + tabw / 2.0))

            if b_idx < len(bands) - 1:
                material.BooleanAdd(rect(frame - 0.3, y + bh + gap_y, width - frame + 0.3, y + bh + gap_y + bone))
            y += bh + 2 * gap_y + bone
    else:
        y = frame + fgap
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
                n = len(units) + 1
                for lab in cfg['designs'][code].get('labels', []):
                    add_text(panel, lab['text'].format(n=n, tag=tag), lab['layer'], lab['at'][0] + dx, lab['at'][1] + dy,
                             lab['size'], lab.get('thickness'), lab.get('angle', 0))
                for sym in cfg['designs'][code].get('symbols', []):
                    add_antenna(panel, sym['layer'], sym['at'][0] + dx, sym['at'][1] + dy, sym['size'])
                outlines.append((code, tag, outline, added))
                units.append(dict(tag=tag, design=code, code=code, row=r + 1, index=len(units) + 1,
                                  x=x + cw / 2, y=y + sh / 2, added=added))
                x += cw + gap_x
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
                if above:
                    n_unit = next(u['index'] for u in units if u['tag'] == tag)
                    add_text(panel, above['text'].format(n=n_unit, tag=tag), 'F.SilkS',
                             x0 + (x1 - x0) / 2 + above.get('dx', -4.4), band_y, above['size'], above.get('thickness'))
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

    if cfg.get('tooling_holes', True):
        for i, (x, y) in enumerate(((2.5, 2.5), (width - 2.5, 2.5), (2.5, height - 2.5), (width - 2.5, height - 2.5))):
            pad_footprint(panel, f'H{i + 1}', x, y, 'tooling')
    if cfg.get('global_fiducials', True):
        for i, (x, y) in enumerate(((3.85, 12.0), (width - 3.85, 12.0), (3.85, height - 18.0))):
            pad_footprint(panel, f'FID{i + 1}', x, y, 'fiducial')
    for i, (x, y) in enumerate(local_fids):
        pad_footprint(panel, f'LF{i + 1}', x, y, 'fiducial')
    credits = cfg.get('credits')
    if credits:
        qs = credits['qr_size']
        q = k.PCB_BARCODE(panel)
        q.SetText(credits['qr']); q.SetKind(k.BARCODE_T_QR_CODE); q.SetErrorCorrection(k.BARCODE_ECC_T_M)
        q.SetLayer(k.F_SilkS); q.SetWidth(MM(qs)); q.SetHeight(MM(qs)); q.SetShowText(False)
        qr_y = height - fbot + credits['qr_y_offset'] if 'qr_y_offset' in credits else height - fbot / 2
        q.SetPosition(pt(frame / 2 + 0.6 + qs / 2, qr_y)); panel.Add(q)
        tx = frame / 2 + 0.6 + qs + 1.5
        for line in credits['lines']:
            add_text(panel, line['text'].format(name=cfg['name'], width=width, height=height, units=len(units)),
                     'F.SilkS', tx, height - fbot + line['y'], line['size'], line.get('thickness'), left=True)
    else:
        ls = min(1.2, frame - 1.0)
        add_text(panel, f'{cfg["name"]}  {width}x{height} mm  {len(units)} tags per panel', 'F.SilkS',
                 width / 2, height - frame / 2, ls)

    optional = set()
    if cfg.get('optional'):
        fit = set(cfg['optional']['fit_units'])
        for u in units:
            des = u.get('design', u.get('code'))
            u['design'] = des
            u['optional_fitted'] = u['index'] in fit if des == cfg['optional'].get('design', des) else None
            for ref, fp in u['added']:
                if ref in cfg['optional']['refs'] and u['index'] not in fit \
                        and des == cfg['optional'].get('design', des):
                    fp.SetDNP(True); fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
                    for pad in fp.Pads():
                        ls = pad.GetLayerSet(); ls.RemoveLayer(k.F_Paste); pad.SetLayerSet(ls)
                    optional.add(fp.GetReference())
    split = list(cfg.get('supervisor_split', {}).items())
    u2 = sorted((n for u in units for ref, n in u['added'] if ref == 'U2'), key=lambda f: f.GetReference())
    order = []
    for code, info in split:
        order += [(code, info['value'])] * info['per_panel']
    if split and len(order) != len(u2):
        raise ValueError(f'supervisor split covers {len(order)} of {len(u2)} U2 placements')
    design_rank = {c: i for i, c in enumerate(cfg['designs'])}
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
    pro = json.loads((CFG.parent / '../irulu-motion/irulu_motion_flex.kicad_pro').resolve().read_text())
    pro['meta']['filename'] = out_pcb.with_suffix('.kicad_pro').name
    pro['sheets'] = []
    pro.setdefault('schematic', {})['top_level_sheets'] = []
    out_pcb.with_suffix('.kicad_pro').write_text(json.dumps(pro, indent=2))
    src = template.resolve().read_text()
    block = re.search(r'\n\t\t\(stackup\n.*?\n\t\t\)\n', src, re.S).group(0)
    text = out_pcb.read_text()

    def kannada_face(m):
        body = m.group(0)
        return body if '(face ' in body else body.replace('(font', f'(font\n\t\t\t\t(face "{KANNADA_FACE}")', 1)
    text = re.sub(r'\(gr_text "[^"]*[\u0C80-\u0CFF][^"]*".*?\(font', kannada_face, text, flags=re.S)
    text = re.sub(r'\n\t\t\(stackup\n.*?\n\t\t\)\n', lambda _: block, text, count=1, flags=re.S) \
        if re.search(r'\n\t\t\(stackup\n', text) else text.replace('\n\t(setup\n', '\n\t(setup' + block.rstrip('\n') + '\n', 1)
    out_pcb.write_text(text)
    subprocess.run([KICAD_CLI, 'pcb', 'drc', '--refill-zones', '--save-board', '-o', str(CFG.parent / '.drc-refill.rpt'),
                    str(out_pcb)], check=False, capture_output=True)
    (CFG.parent / '.drc-refill.rpt').unlink(missing_ok=True)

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
            des = u.get('design', u.get('code'))
            w.writerow([u['tag'], des, u['row'], f'{u["x"]:.2f}', f'{height - u["y"]:.2f}',
                        'yes' if u.get('optional_fitted') else ('no' if cfg.get('optional') else '-'),
                        cfg['designs'][des]['label']])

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
        per[u.get('design', u.get('code'))] += 1
    total = {c: n * cfg['panels'] for c, n in per.items()}
    print(f'panel {width} x {height} mm, {len(units)} units:', dict(per), '| order', cfg['panels'], 'panels:', total)
    print('BOM lines', len(bom), '| placements per panel', len(cpl))


if __name__ == '__main__':
    main()
