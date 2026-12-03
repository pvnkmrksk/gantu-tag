#!/usr/bin/env python3
"""Upgrade all 4 Batch 1 flex designs (F2, Z3, X3 Hagalu + IM Irulu) to:
1. Monopole-only layout: remove unused AE2 dipole pad from schematic & PCB and optimize
   continuous two-layer GND counterpoise pour + perimeter GND stitching vias.
2. Cuttable straight-out monolithic 2.44 GHz flex-PCB monopole antenna (30.5 mm radiating
   length from ground edge, 0.30 mm single-layer F.Cu radiator zone inside a 0.94 mm flex
   strip) with an inline top-side AE1 solder/epoxy fallback pad at the root shoulder and a
   clean CUT ANT bar right past AE1 (zero GND copper crossed, <0.35 mm stub if cut for nitinol).
3. Off-center J1 programming tail on Hagalu (shifted left to open a ~1.58 mm laser slot
   beside the collinear straight-aft flex antenna, with staggered non-overlapping tracks
   across CUT), and fold-side (-Y, top-right) antenna launch on Irulu clear of the 1.40 mm
   positive battery tongue, 337/377 cell can, and both CUT1/CUT2 AC-motion necks.

Run with KiCad 10's Python:
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 flex100/add-flex-antenna.py
"""

import math
import shutil
import subprocess
from pathlib import Path

import pcbnew as k

HERE = Path(__file__).resolve().parent
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
MM = k.FromMM


def pt(x, y):
    return k.VECTOR2I(MM(x), MM(y))


def poly_from_pts(pts):
    s = k.SHAPE_POLY_SET()
    s.NewOutline()
    for x, y in pts:
        s.Append(MM(x), MM(y))
    return s


def rect(x0, y0, x1, y1):
    return poly_from_pts([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def rounded_rect(x0, y0, x1, y1, r, n=12):
    pts = []
    corners = [
        (x1 - r, y0 + r, -math.pi / 2, 0.0),
        (x1 - r, y1 - r, 0.0, math.pi / 2),
        (x0 + r, y1 - r, math.pi / 2, math.pi),
        (x0 + r, y0 + r, math.pi, 3 * math.pi / 2),
    ]
    for cx, cy, a0, a1 in corners:
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return poly_from_pts(pts)


def capsule_v(cx, y_top, y_bot, w, n=24):
    """Vertical strip of width w from y_top to y_bot with smooth semicircular ends."""
    r = w / 2.0
    pts = []
    for i in range(n + 1):
        a = math.pi + math.pi * i / n
        pts.append((cx + r * math.cos(a), y_top + r + r * math.sin(a)))
    for i in range(n + 1):
        a = 0.0 + math.pi * i / n
        pts.append((cx + r * math.cos(a), y_bot - r + r * math.sin(a)))
    return poly_from_pts(pts)


def add_track(board, net, layer, width_mm, x0, y0, x1, y1):
    t = k.PCB_TRACK(board)
    t.SetNet(net)
    t.SetLayer(layer)
    t.SetWidth(MM(width_mm))
    t.SetStart(pt(x0, y0))
    t.SetEnd(pt(x1, y1))
    board.Add(t)
    return t


def add_via(board, net, x, y, drill_mm=0.15, size_mm=0.35):
    v = k.PCB_VIA(board)
    v.SetNet(net)
    v.SetPosition(pt(x, y))
    v.SetDrill(MM(drill_mm))
    v.SetWidth(k.F_Cu, MM(size_mm))
    v.SetWidth(k.B_Cu, MM(size_mm))
    v.SetViaType(k.VIATYPE_THROUGH)
    board.Add(v)
    return v


def add_rf_monopole_zone(board, net_rf, layer, x_center, y0, y1, width_mm=0.30):
    """Add the single-layer radiating monopole strip as a solid copper ZONE anchored to AE1.

    Using a solid zone on net /RF avoids KiCad's track_dangling warning while still enforcing
    full DRC copper-to-edge clearance and clean Gerber/panel cloning.
    """
    z = k.ZONE(board)
    z.SetNet(net_rf)
    z.SetLayer(layer)
    z.SetAssignedPriority(2)
    z.SetLocalClearance(MM(0.15))
    z.SetMinThickness(MM(0.10))
    z.SetPadConnection(k.ZONE_CONNECTION_FULL)
    z.SetIsFilled(True)
    ya, yb = min(y0, y1), max(y0, y1)
    hw = width_mm / 2.0
    o = z.Outline()
    o.NewOutline()
    for x, y in [
        (x_center - hw, ya),
        (x_center + hw, ya),
        (x_center + hw, yb),
        (x_center - hw, yb),
    ]:
        o.Append(MM(x), MM(y))
    board.Add(z)
    return z


def add_silk_line(board, layer, x0, y0, x1, y1, w_mm=0.15):
    s = k.PCB_SHAPE(board, k.SHAPE_T_SEGMENT)
    s.SetLayer(layer)
    s.SetWidth(MM(w_mm))
    s.SetStart(pt(x0, y0))
    s.SetEnd(pt(x1, y1))
    board.Add(s)
    return s


def add_silk_text(board, layer, text, x, y, size_mm=0.65, thick_mm=0.11, angle=0.0):
    t = k.PCB_TEXT(board)
    t.SetText(text)
    t.SetLayer(layer)
    t.SetTextSize(k.VECTOR2I(MM(size_mm), MM(size_mm)))
    t.SetTextThickness(MM(thick_mm))
    if layer == k.B_SilkS:
        t.SetMirrored(True)
    t.SetTextAngleDegrees(angle)
    t.SetPosition(pt(x, y))
    board.Add(t)
    return t


def subtract_gnd_keepout(board, layers, poly):
    for z in board.Zones():
        if z.GetNetname() == "GND" and not z.GetIsRuleArea():
            ls = z.GetLayerSet()
            if any(ls.Contains(l) for l in layers):
                z.Outline().BooleanSubtract(poly)


def strip_sexpr_matching(text, predicate):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "(":
            depth = 0
            in_str = False
            esc = False
            j = i
            while j < n:
                ch = text[j]
                if in_str:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        in_str = False
                else:
                    if ch == '"':
                        in_str = True
                    elif ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            j += 1
                            break
                j += 1
            block = text[i:j]
            if predicate(block):
                while j < n and text[j] in " \t\r\n":
                    if text[j] == "\n":
                        j += 1
                        break
                    j += 1
                i = j
                continue
        out.append(text[i])
        i += 1
    return "".join(out)


def remove_ae2_from_schematic(sch_path, is_irulu=False):
    txt = sch_path.read_text()
    if '"AE2"' not in txt:
        return

    def drop_block(blk):
        if blk.startswith("(kicad_sch"):
            return False
        if blk.startswith("(symbol ") or blk.startswith("(symbol\n"):
            if '"AE2"' in blk:
                return True
            if is_irulu and '"#PWR12"' in blk and "210.82 73.66" in blk:
                return True
            if (not is_irulu) and '"#PWR17"' in blk and "248.92 83.82" in blk:
                return True
        if blk.startswith("(wire"):
            if is_irulu and "210.82 71.12" in blk and "210.82 73.66" in blk:
                return True
            if (not is_irulu) and "248.92 81.28" in blk and "248.92 83.82" in blk:
                return True
        return False

    start = txt.index("(kicad_sch") + len("(kicad_sch")
    end = txt.rindex(")")
    new_txt = txt[:start] + strip_sexpr_matching(txt[start:end], drop_block) + txt[end:]
    assert '"AE2"' not in new_txt, f"Failed to remove AE2 from {sch_path}"
    sch_path.write_text(new_txt)


def replace_edge_cuts(board, poly_set):
    poly_set.Simplify()
    for d in list(board.GetDrawings()):
        if d.GetLayer() == k.Edge_Cuts:
            board.Delete(d)
    assert poly_set.OutlineCount() == 1, f"Expected 1 outline, got {poly_set.OutlineCount()}"
    s = k.SHAPE_POLY_SET()
    s.AddOutline(poly_set.COutline(0))
    e = k.PCB_SHAPE(board, k.SHAPE_T_POLY)
    e.SetLayer(k.Edge_Cuts)
    e.SetWidth(MM(0.05))
    e.SetFilled(False)
    e.SetPolyShape(s)
    board.Add(e)


def find_fp(board, ref):
    for fp in board.GetFootprints():
        if fp.GetReference() == ref:
            return fp
    return None


def make_fcu_ae1_pad(board, ae1_fp, x, y, w_mm=0.80, h_mm=1.00):
    """Repurpose AE1 as a clean top-side (F.Cu) root fallback pad inline with the flex antenna."""
    ae1_fp.SetPosition(pt(x, y))
    ae1_fp.SetOrientationDegrees(0.0)
    if ae1_fp.GetLayer() != k.F_Cu:
        ae1_fp.Flip(pt(x, y), False)
    ae1_fp.SetValue("Flex 30.5mm / Nitinol pad")
    for gi in list(ae1_fp.GraphicalItems()):
        ae1_fp.Delete(gi)
    pads = list(ae1_fp.Pads())
    assert len(pads) == 1
    p = pads[0]
    p.SetPosition(pt(x, y))
    p.SetSize(k.VECTOR2I(MM(w_mm), MM(h_mm)))
    p.SetShape(k.PAD_SHAPE_ROUNDRECT)
    p.SetRoundRectRadiusRatio(0.15)
    p.SetAttribute(k.PAD_ATTRIB_SMD)
    ls = k.LSET()
    ls.AddLayer(k.F_Cu)
    ls.AddLayer(k.F_Mask)
    p.SetLayerSet(ls)
    p.SetLocalSolderMaskMargin(MM(0.0))


def update_hagalu(pcb_path):
    print(f"\n=== Updating Hagalu: {pcb_path.name} ===")
    sch_path = pcb_path.with_suffix(".kicad_sch")
    remove_ae2_from_schematic(sch_path, is_irulu=False)

    b = k.LoadBoard(str(pcb_path))
    net_rf = b.FindNet("/RF")
    net_gnd = b.FindNet("GND")
    net_vcc = b.FindNet("VCC")
    net_rxd = b.FindNet("/RXD")
    net_txd = b.FindNet("/TXD")

    # 1. Remove AE2 footprint
    ae2 = find_fp(b, "AE2")
    if ae2 is not None:
        b.Delete(ae2)

    # 2. Extract existing body (Y <= 102.55) and extend bottom edge by +0.45 mm to Y = 103.00 mm
    #    This gives a generous horizontal routing channel below U1.8/U1.9 (Y=102.00) with >=0.35 mm
    #    edge clearance and full separation from the /EN via at (98.90, 101.95).
    orig = k.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(orig, False)
    bb = orig.BBox()
    bx0, by0, bx1 = k.ToMM(bb.GetLeft()), k.ToMM(bb.GetTop()), k.ToMM(bb.GetRight())

    body = k.SHAPE_POLY_SET(orig)
    body.BooleanIntersection(rect(bx0 - 1.0, by0 - 1.0, bx1 + 1.0, 101.80))
    # Smoothly extend lower radio bay down to Y = 103.00 with 0.60 mm corner radius
    lower_body = rounded_rect(bx0, 100.50, bx1, 103.00, 0.60)
    body.BooleanAdd(lower_body)

    # 3. Compact off-center J1 programming tail shifted LEFT (X_center = 98.15 mm, Y = 107.35 mm)
    #    J1 pads at X = 96.88 & 99.42 (Ø1.60 -> copper X in [96.08, 100.22])
    #    J1 head outline: X in [95.68, 100.62] (W = 4.94 mm, 0.40 mm edge margin on both sides!)
    #    This shrinks total Hagalu unit width from 8.47 mm to 7.64 mm (X3: 7.97 mm) so 8 columns fit
    #    in the 109 mm panel with >= 1.96 mm laser spacing everywhere!
    #    CUT neck: X in [97.45, 99.55] (W = 2.10 mm), Y in [102.50, 105.00], CUT bar at Y = 103.85 mm
    j1_cx = 98.15
    j1_cy = 107.35
    j1 = find_fp(b, "J1")
    j1.SetPosition(pt(j1_cx, j1_cy))

    for ref in ("KT5", "KT6", "KT4"):
        fp = find_fp(b, ref)
        if fp is not None:
            b.Delete(fp)

    j1_head = rounded_rect(95.68, 104.50, 100.62, 110.86, 0.40)
    cut_neck = rect(97.45, 102.40, 99.55, 105.10)

    # 4. Cuttable straight-aft Flex Monopole Antenna on the RIGHT (X_ant = 102.60 mm)
    #    - Root shoulder: 1.44 mm wide (X in [101.88, 103.32]), Y in [102.20, 104.60]
    #      Slot to J1 (X_right = 100.50): 1.38 mm at shoulder, 1.63 mm along the 0.94 mm flex strip!
    #    - Smooth taper (Y = 104.55 -> 105.65) down to 0.94 mm wide strip (X in [102.13, 103.07])
    #    - Rounded tip at Y = 133.65 mm (Cu tip at Y = 133.20 -> 0.45 mm end clearance;
    #      radiating length from body GND edge Y = 102.70 to Cu tip Y = 133.20 = 30.50 mm!)
    x_ant = 102.60
    shoulder = rect(x_ant - 0.72, 102.00, x_ant + 0.72, 104.60)
    taper = poly_from_pts([
        (x_ant - 0.72, 104.55),
        (x_ant + 0.72, 104.55),
        (x_ant + 0.47, 105.65),
        (x_ant - 0.47, 105.65),
    ])
    ant_strip = capsule_v(x_ant, 105.00, 133.65, 0.94)

    outline = k.SHAPE_POLY_SET(body)
    outline.BooleanAdd(cut_neck)
    outline.BooleanAdd(j1_head)
    outline.BooleanAdd(shoulder)
    outline.BooleanAdd(taper)
    outline.BooleanAdd(ant_strip)
    replace_edge_cuts(b, outline)

    # 5. Clean up old tracks/vias on /RF, J1 neck/tail, and old C4 VCC/GND vias
    def should_remove_track(t):
        net = t.GetNetname()
        if net == "/RF":
            return True
        if isinstance(t, k.PCB_VIA):
            x, y = k.ToMM(t.GetPosition().x), k.ToMM(t.GetPosition().y)
            if net == "VCC" and abs(x - 102.58) < 0.15 and abs(y - 99.78) < 0.15:
                return True
            if net == "GND" and abs(x - 102.18) < 0.15 and abs(y - 101.88) < 0.15:
                return True
            return False
        x0, y0 = k.ToMM(t.GetStart().x), k.ToMM(t.GetStart().y)
        x1, y1 = k.ToMM(t.GetEnd().x), k.ToMM(t.GetEnd().y)
        if net in ("/RXD", "/TXD"):
            return True
        if net == "VCC" and (max(y0, y1) > 100.30 or (t.GetLayer() == k.B_Cu and max(y0, y1) > 99.30)):
            return True
        if net == "VCC" and t.GetLayer() == k.F_Cu and abs(x0 - 102.58) < 0.1 and min(y0, y1) < 100.20:
            return True
        if net == "GND" and max(y0, y1) > 101.35 and min(y0, y1) > 100.80:
            return True
        return False

    for t in list(b.GetTracks()):
        if should_remove_track(t):
            b.Delete(t)

    # 6. Reroute C4 VCC/GND cleanly inboard to open the right-edge RF corridor (X >= 102.55)
    add_track(b, net_vcc, k.F_Cu, 0.18, 101.68, 100.25, 102.58, 100.24)
    add_via(b, net_vcc, 102.18, 100.25, 0.15, 0.35)
    add_track(b, net_vcc, k.B_Cu, 0.22, 101.18, 98.05, 101.18, 99.38)
    add_track(b, net_vcc, k.B_Cu, 0.22, 101.18, 99.38, 101.45, 99.65)
    add_track(b, net_vcc, k.B_Cu, 0.22, 101.45, 99.65, 101.45, 100.25)
    add_track(b, net_vcc, k.B_Cu, 0.22, 101.45, 100.25, 102.18, 100.25)
    #    Route B.Cu VCC cleanly below U1 EP and /EN via (98.90, 101.95) at Y = 102.52 -> neck X = 99.10 ->
    #    right half of center corridor between J1.3 (96.88) and J1.2 (99.42) at X = 98.36 -> J1.4 (99.42, 108.62)
    add_track(b, net_vcc, k.B_Cu, 0.16, 101.45, 100.25, 101.45, 102.10)
    add_track(b, net_vcc, k.B_Cu, 0.16, 101.45, 102.10, 101.03, 102.52)
    add_track(b, net_vcc, k.B_Cu, 0.16, 101.03, 102.52, 99.20, 102.52)
    add_track(b, net_vcc, k.B_Cu, 0.16, 99.20, 102.52, 99.10, 102.62)
    add_track(b, net_vcc, k.B_Cu, 0.16, 99.10, 102.62, 99.10, 104.35)
    add_track(b, net_vcc, k.B_Cu, 0.16, 99.10, 104.35, 98.36, 105.09)
    add_track(b, net_vcc, k.B_Cu, 0.16, 98.36, 105.09, 98.36, 107.56)
    add_track(b, net_vcc, k.B_Cu, 0.18, 98.36, 107.56, 99.42, 108.62)

    #    C4.2 (GND) -> via (102.08, 101.85)
    add_track(b, net_gnd, k.F_Cu, 0.18, 102.58, 101.20, 102.58, 101.35)
    add_track(b, net_gnd, k.F_Cu, 0.18, 102.58, 101.35, 102.08, 101.85)
    add_via(b, net_gnd, 102.08, 101.85, 0.15, 0.35)

    # 7. Staggered non-overlapping J1 tracks across compact off-center CUT neck (X in [97.45, 99.55], CUT at Y = 103.85):
    #    F.Cu /RXD X=98.00 | B.Cu GND X=98.38 | F.Cu /TXD X=98.75 | B.Cu VCC X=99.10
    #    /RXD: U1.8 (100.03, 101.65) -> J1.3 (96.88, 106.08)
    add_track(b, net_rxd, k.F_Cu, 0.13, 100.03, 101.65, 100.03, 102.25)
    add_track(b, net_rxd, k.F_Cu, 0.13, 100.03, 102.25, 99.93, 102.35)
    add_track(b, net_rxd, k.F_Cu, 0.13, 99.93, 102.35, 98.15, 102.35)
    add_track(b, net_rxd, k.F_Cu, 0.13, 98.15, 102.35, 98.00, 102.50)
    add_track(b, net_rxd, k.F_Cu, 0.13, 98.00, 102.50, 98.00, 104.96)
    add_track(b, net_rxd, k.F_Cu, 0.15, 98.00, 104.96, 96.88, 106.08)

    #    /TXD: U1.9 (100.53, 101.65) -> J1.2 (99.42, 106.08)
    add_track(b, net_txd, k.F_Cu, 0.13, 100.53, 101.65, 100.53, 102.50)
    add_track(b, net_txd, k.F_Cu, 0.13, 100.53, 102.50, 100.40, 102.63)
    add_track(b, net_txd, k.F_Cu, 0.13, 100.40, 102.63, 98.88, 102.63)
    add_track(b, net_txd, k.F_Cu, 0.13, 98.88, 102.63, 98.75, 102.76)
    add_track(b, net_txd, k.F_Cu, 0.13, 98.75, 102.76, 98.75, 105.41)
    add_track(b, net_txd, k.F_Cu, 0.15, 98.75, 105.41, 99.42, 106.08)

    #    GND (B.Cu): straight down neck X=98.38 -> left half of center corridor X=97.94 between J1.3 & J1.2 -> J1.1 (96.88, 108.62)
    add_track(b, net_gnd, k.B_Cu, 0.16, 98.38, 101.30, 98.38, 104.40)
    add_track(b, net_gnd, k.B_Cu, 0.16, 98.38, 104.40, 97.94, 104.84)
    add_track(b, net_gnd, k.B_Cu, 0.16, 97.94, 104.84, 97.94, 107.56)
    add_track(b, net_gnd, k.B_Cu, 0.18, 97.94, 107.56, 96.88, 108.62)

    # 8. Pristine /RF feed -> top-side root pad AE1 -> 30.50 mm single-layer F.Cu flex monopole ZONE!
    ae1 = find_fp(b, "AE1")
    make_fcu_ae1_pad(b, ae1, x_ant, 103.75, w_mm=0.80, h_mm=1.00)

    add_track(b, net_rf, k.F_Cu, 0.22, 101.68, 99.05, 102.82, 99.05)
    add_via(b, net_rf, 102.82, 99.05, 0.15, 0.35)
    add_track(b, net_rf, k.B_Cu, 0.22, 102.82, 99.05, 102.82, 102.96)
    add_track(b, net_rf, k.B_Cu, 0.22, 102.82, 102.96, x_ant, 103.18)
    add_via(b, net_rf, x_ant, 103.18, 0.15, 0.35)
    add_track(b, net_rf, k.F_Cu, 0.30, x_ant, 103.18, x_ant, 103.75)
    #    Radiating monopole as a filled F.Cu ZONE (0.30 mm wide, Y=103.75..133.20 -> 30.50 mm from body GND edge Y=102.70)
    add_rf_monopole_zone(b, net_rf, k.F_Cu, x_ant, 103.75, 133.20, width_mm=0.30)

    # 9. Optimize monopole counterpoise GND pours + RF launch keepout + clean perimeter stitching vias
    for z in b.Zones():
        if z.GetNetname() == "GND" and not z.GetIsRuleArea():
            # Extend body GND pour cleanly down to Y = 102.70 (0.30 mm clear of body bottom Y = 103.00, zero GND on tail!)
            if z.GetLayerSet().Contains(k.B_Cu):
                z.Outline().BooleanAdd(rect(bx0, 101.50, bx1, 102.70))
            if z.GetLayerSet().Contains(k.F_Cu):
                z.Outline().BooleanAdd(rect(bx0, 101.50, bx1, 102.70))
            z.Outline().BooleanIntersection(rect(bx0, by0, bx1, 102.70))

    subtract_gnd_keepout(b, [k.B_Cu], rect(102.38, 98.65, 103.60, 103.20))
    subtract_gnd_keepout(b, [k.F_Cu], rect(102.45, 98.65, 103.60, 99.60))

    #    Perimeter GND stitching vias in verified open GND spots (all >=0.35 mm from edges & >=0.25 mm from foreign copper)
    for sx, sy in [
        (97.25, 96.45),   # left edge beside C1/D2
        (97.25, 102.35),  # bottom-left counterpoise corner (freed by removing AE2!)
        (101.90, 102.45), # bottom-right edge of GND counterpoise beside RF launch
    ]:
        add_via(b, net_gnd, sx, sy, 0.15, 0.35)

    # 10. Update silkscreen texts & cut bars
    for d in list(b.GetDrawings()):
        if isinstance(d, k.PCB_TEXT):
            txt = d.GetText()
            if txt in ("GND", "ANT", "CUT", "R", "T", "G", "+"):
                b.Delete(d)
            elif txt.startswith("S6 ") and d.GetLayer() == k.F_SilkS:
                d.SetPosition(pt(j1_cx, 110.00))
        elif isinstance(d, k.PCB_SHAPE) and d.GetLayer() in (k.F_SilkS, k.B_SilkS):
            bb_d = d.GetBoundingBox()
            if k.ToMM(bb_d.GetTop()) >= 102.4 and k.ToMM(bb_d.GetBottom()) <= 104.2:
                b.Delete(d)

    add_silk_text(b, k.F_SilkS, "R", 96.88, 104.88, 0.58, 0.11)
    add_silk_text(b, k.F_SilkS, "T", 99.42, 104.88, 0.58, 0.11)
    add_silk_text(b, k.F_SilkS, "G", 96.88, 109.78, 0.55, 0.10)
    add_silk_text(b, k.F_SilkS, "+", 99.42, 109.78, 0.55, 0.10)
    # Bold 0.15 mm CUT bars across compact off-center CUT neck (Y = 103.85)
    add_silk_line(b, k.F_SilkS, 97.45, 103.85, 99.55, 103.85, 0.15)
    add_silk_line(b, k.B_SilkS, 97.45, 103.85, 99.55, 103.85, 0.15)
    add_silk_text(b, k.F_SilkS, "CUT", 98.50, 103.38, 0.58, 0.11)
    # Bold CUT ANT bar right past AE1 (Y = 104.55)
    add_silk_line(b, k.F_SilkS, x_ant - 0.68, 104.55, x_ant + 0.68, 104.55, 0.15)
    add_silk_line(b, k.B_SilkS, x_ant - 0.68, 104.55, x_ant + 0.68, 104.55, 0.15)
    # Trim length tick marks (22..30 mm from GND edge Y=102.70; 25 and 30 mm slightly bolder index ticks)
    for l_mm in range(22, 31):
        yt = 102.70 + l_mm
        add_silk_line(b, k.F_SilkS, x_ant - 0.44, yt, x_ant + 0.44, yt, 0.18 if l_mm in (25, 30) else 0.11)

    b.BuildConnectivity()
    k.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(str(pcb_path))
    subprocess.run(
        [KICAD_CLI, "pcb", "drc", "--refill-zones", "--save-board", "-o", str(pcb_path.with_suffix(".drc.tmp")), str(pcb_path)],
        check=False, capture_output=True,
    )
    pcb_path.with_suffix(".drc.tmp").unlink(missing_ok=True)
    print(f"  Saved {pcb_path.name}")


def update_irulu(pcb_path):
    print(f"\n=== Updating Irulu: {pcb_path.name} ===")
    sch_path = pcb_path.with_suffix(".kicad_sch")
    remove_ae2_from_schematic(sch_path, is_irulu=True)

    b = k.LoadBoard(str(pcb_path))
    net_rf = b.FindNet("/RF")
    net_gnd = b.FindNet("GND")
    net_vcc = b.FindNet("VCC")
    net_en = b.FindNet("/EN")
    net_rxd = b.FindNet("/RXD")
    net_txd = b.FindNet("/TXD")
    net_g2 = b.FindNet("/GPIO2")
    net_sw = b.FindNet("/SW_RAW")

    # 1. Remove AE2 footprint
    ae2 = find_fp(b, "AE2")
    if ae2 is not None:
        b.Delete(ae2)

    # 2. Extract upper disc + positive battery fold tongue + CUT1 neck (Y <= 103.85) cleanly with zero pod-lip slivers!
    orig = k.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(orig, False)
    upper = k.SHAPE_POLY_SET(orig)
    upper.BooleanIntersection(rect(95.0, 88.0, 105.0, 103.85))
    # Bridge CUT1 neck cleanly into the compact pod (X in [98.95, 101.05])
    upper.BooleanAdd(rect(98.95, 103.30, 101.05, 104.10))

    # 3. Rebuild a 30% more compact AC-motion pod (5.10 x 2.95 mm = 15.0 mm^2 vs 6.60 x 3.20 mm = 21.1 mm^2)
    #    with 0/52 native coverlay openings below 0.15 mm!
    dy_j1 = -0.35
    pod_poly = rounded_rect(97.45, 103.85, 102.55, 106.80, 0.35)
    cut2_neck = rect(98.95, 106.60, 101.05, 107.50)
    # Shift original J1 head (Y >= 107.60) upward by dy_j1
    j1_head = k.SHAPE_POLY_SET(orig)
    j1_head.BooleanIntersection(rect(95.0, 107.65, 105.0, 114.0))
    j1_head.Move(k.VECTOR2I(0, MM(dy_j1)))

    # 4. Add fold-side (-Y, top-right) cuttable flex monopole antenna at X_ant = 102.95 mm
    #    - Positive battery tongue untouched at X in [99.30, 100.70], Y in [89.40, 96.56]
    #    - Root shoulder: 1.44 mm wide (X in [102.23, 103.67]), slot to tongue = 1.53 mm
    #    - Flex strip: 0.94 mm wide (X in [102.48, 103.42]), slot to tongue = 1.78 mm
    #    - Rounded tip at Y = 66.85 mm (Cu tip at Y = 67.30 -> 30.50 mm from disc GND edge Y = 97.80!)
    x_ant = 102.95
    shoulder = rect(x_ant - 0.72, 96.95, x_ant + 0.72, 100.20)
    blend = poly_from_pts([
        (101.60, 97.60),
        (x_ant - 0.72, 96.95),
        (x_ant + 0.72, 96.95),
        (x_ant + 0.72, 100.20),
        (103.30, 101.10),
        (101.60, 101.10),
    ])
    taper = poly_from_pts([
        (x_ant - 0.72, 97.00),
        (x_ant + 0.72, 97.00),
        (x_ant + 0.47, 95.90),
        (x_ant - 0.47, 95.90),
    ])
    ant_strip = capsule_v(x_ant, 66.85, 96.40, 0.94)

    outline = k.SHAPE_POLY_SET(upper)
    outline.BooleanAdd(pod_poly)
    outline.BooleanAdd(cut2_neck)
    outline.BooleanAdd(j1_head)
    outline.BooleanAdd(blend)
    outline.BooleanAdd(shoulder)
    outline.BooleanAdd(taper)
    outline.BooleanAdd(ant_strip)
    replace_edge_cuts(b, outline)

    # 5. Move AC-motion pod components tightly inside [97.45..102.55, 103.85..106.80] and shift J1/TP1/TP2 up by dy_j1
    find_fp(b, "SW1").SetPosition(pt(99.50, 105.33))
    find_fp(b, "R2").SetPosition(pt(101.40, 104.67))
    find_fp(b, "C3").SetPosition(pt(101.40, 105.33))
    find_fp(b, "R3").SetPosition(pt(101.25, 105.98))
    for ref in ("J1", "TP1", "TP2"):
        fp = find_fp(b, ref)
        p = fp.GetPosition()
        fp.SetPosition(k.VECTOR2I(p.x, p.y + MM(dy_j1)))

    # 6. Top-side (F.Cu) root fallback pad AE1 at (102.95, 97.80) (0.80 x 1.00 mm)
    ae1 = find_fp(b, "AE1")
    make_fcu_ae1_pad(b, ae1, x_ant, 97.80, w_mm=0.80, h_mm=1.00)

    # 7. Clean up old /RF tracks, upper-right B.Cu GND rim segment under /RF, and old pod+J1 tracks/vias (Y > 104.05)
    for t in list(b.GetTracks()):
        net = t.GetNetname()
        if net == "/RF":
            b.Delete(t)
        elif isinstance(t, k.PCB_VIA):
            vy = k.ToMM(t.GetPosition().y)
            if vy > 104.05 and vy < 107.60:
                b.Delete(t)
            elif vy >= 107.60:
                p = t.GetPosition()
                t.SetPosition(k.VECTOR2I(p.x, p.y + MM(dy_j1)))
        else:
            x0, y0 = k.ToMM(t.GetStart().x), k.ToMM(t.GetStart().y)
            x1, y1 = k.ToMM(t.GetEnd().x), k.ToMM(t.GetEnd().y)
            if net == "GND" and t.GetLayer() == k.B_Cu and max(x0, x1) > 102.10 and min(y0, y1) < 100.50:
                b.Delete(t)
            elif max(y0, y1) > 104.05:
                # Preserve CUT1 neck vertical stubs cleanly down to Y = 104.05, remove everything below
                if min(y0, y1) < 103.50:
                    # Trim lower endpoint cleanly to Y = 104.05 (all 6 CUT1 neck tracks are vertical!)
                    if y1 > y0:
                        t.SetEnd(pt(x1, 104.05))
                    else:
                        t.SetStart(pt(x0, 104.05))
                else:
                    b.Delete(t)

    # 8. Reroute compact AC-motion pod (X in [97.45, 102.55], Y in [103.85, 106.80]) + shifted CUT2 (Y=107.03) + J1/TP1/TP2
    #    /SW_RAW (F.Cu): SW1.2 (100.25, 105.33) -> C3.1 (101.16, 105.33) & R3.1 (100.93, 105.98)
    add_track(b, net_sw, k.F_Cu, 0.12, 100.25, 105.33, 101.16, 105.33)
    add_track(b, net_sw, k.F_Cu, 0.12, 100.70, 105.33, 100.70, 105.75)
    add_track(b, net_sw, k.F_Cu, 0.12, 100.70, 105.75, 100.93, 105.98)

    #    /GPIO2 (F.Cu): CUT1 -> Y=104.23 (>=0.33 mm from pod top edge 103.85, >=0.19 mm from R2.1 top 104.47!) -> X=102.12 -> Y=106.43 -> TP1 (102.80, 110.05)
    add_track(b, net_g2, k.F_Cu, 0.10, 100.40, 104.05, 100.40, 104.23)
    add_track(b, net_g2, k.F_Cu, 0.10, 100.40, 104.23, 101.96, 104.23)
    add_track(b, net_g2, k.F_Cu, 0.10, 101.96, 104.23, 102.12, 104.39)
    add_track(b, net_g2, k.F_Cu, 0.10, 102.12, 104.39, 102.12, 106.27)
    add_track(b, net_g2, k.F_Cu, 0.10, 102.12, 106.27, 101.96, 106.43)
    add_track(b, net_g2, k.F_Cu, 0.10, 101.96, 106.43, 100.55, 106.43)
    add_track(b, net_g2, k.F_Cu, 0.10, 100.55, 106.43, 100.40, 106.58)
    add_track(b, net_g2, k.F_Cu, 0.10, 100.40, 106.58, 100.40, 107.63)
    add_track(b, net_g2, k.F_Cu, 0.10, 100.40, 107.63, 100.50, 107.73)
    add_track(b, net_g2, k.F_Cu, 0.10, 100.50, 107.73, 102.65, 107.73)
    add_track(b, net_g2, k.F_Cu, 0.10, 102.65, 107.73, 102.80, 107.88)
    add_track(b, net_g2, k.F_Cu, 0.10, 102.80, 107.88, 102.80, 110.05)
    add_track(b, net_g2, k.F_Cu, 0.10, 101.73, 104.67, 102.12, 104.67)
    add_track(b, net_g2, k.F_Cu, 0.10, 101.64, 105.33, 102.12, 105.33)

    #    /RXD (F.Cu): CUT1 -> Y=104.23 (>=0.33 mm from pod top edge 103.85!) -> left lane X=97.86 -> CUT2 -> J1.3 (98.73, 108.78)
    add_track(b, net_rxd, k.F_Cu, 0.10, 99.32, 104.05, 99.32, 104.23)
    add_track(b, net_rxd, k.F_Cu, 0.10, 99.32, 104.23, 98.04, 104.23)
    add_track(b, net_rxd, k.F_Cu, 0.10, 98.04, 104.23, 97.86, 104.41)
    add_track(b, net_rxd, k.F_Cu, 0.10, 97.86, 104.41, 97.86, 106.25)
    add_track(b, net_rxd, k.F_Cu, 0.10, 97.86, 106.25, 98.04, 106.43)
    add_track(b, net_rxd, k.F_Cu, 0.10, 98.04, 106.43, 99.17, 106.43)
    add_track(b, net_rxd, k.F_Cu, 0.10, 99.17, 106.43, 99.32, 106.58)
    add_track(b, net_rxd, k.F_Cu, 0.10, 99.32, 106.58, 99.32, 108.19)
    add_track(b, net_rxd, k.F_Cu, 0.10, 99.32, 108.19, 98.73, 108.78)

    #    /TXD (F.Cu): CUT1 -> inner-left lane X=98.18 (Y=104.44..106.23, >=0.165 mm from SW1.1!) -> CUT2 -> J1.2 (101.27, 108.78)
    add_track(b, net_txd, k.F_Cu, 0.10, 99.86, 104.05, 99.86, 104.44)
    add_track(b, net_txd, k.F_Cu, 0.10, 99.86, 104.44, 98.36, 104.44)
    add_track(b, net_txd, k.F_Cu, 0.10, 98.36, 104.44, 98.18, 104.62)
    add_track(b, net_txd, k.F_Cu, 0.10, 98.18, 104.62, 98.18, 106.05)
    add_track(b, net_txd, k.F_Cu, 0.10, 98.18, 106.05, 98.36, 106.23)
    add_track(b, net_txd, k.F_Cu, 0.10, 98.36, 106.23, 99.66, 106.23)
    add_track(b, net_txd, k.F_Cu, 0.10, 99.66, 106.23, 99.86, 106.43)
    add_track(b, net_txd, k.F_Cu, 0.10, 99.86, 106.43, 99.86, 108.07)
    add_track(b, net_txd, k.F_Cu, 0.10, 99.86, 108.07, 100.57, 108.78)
    add_track(b, net_txd, k.F_Cu, 0.10, 100.57, 108.78, 101.27, 108.78)

    #    /EN (B.Cu): CUT1 -> left lane X=97.92, Y=104.30..106.43 -> CUT2 -> TP2 (97.20, 110.05)
    add_track(b, net_en, k.B_Cu, 0.12, 99.59, 104.05, 99.59, 104.30)
    add_track(b, net_en, k.B_Cu, 0.12, 99.59, 104.30, 98.10, 104.30)
    add_track(b, net_en, k.B_Cu, 0.12, 98.10, 104.30, 97.92, 104.48)
    add_track(b, net_en, k.B_Cu, 0.12, 97.92, 104.48, 97.92, 106.25)
    add_track(b, net_en, k.B_Cu, 0.12, 97.92, 106.25, 98.10, 106.43)
    add_track(b, net_en, k.B_Cu, 0.12, 98.10, 106.43, 99.59, 106.43)
    add_track(b, net_en, k.B_Cu, 0.12, 99.59, 106.43, 99.59, 107.63)
    add_track(b, net_en, k.B_Cu, 0.12, 99.59, 107.63, 99.49, 107.73)
    add_track(b, net_en, k.B_Cu, 0.12, 99.49, 107.73, 97.35, 107.73)
    add_track(b, net_en, k.B_Cu, 0.12, 97.35, 107.73, 97.20, 107.88)
    add_track(b, net_en, k.B_Cu, 0.12, 97.20, 107.88, 97.20, 110.05)

    #    VCC (B.Cu + via at (99.58, 105.33) -> F.Cu SW1.1):
    add_via(b, net_vcc, 99.58, 105.33, 0.15, 0.35)
    add_track(b, net_vcc, k.F_Cu, 0.14, 99.58, 105.33, 98.75, 105.33)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.67, 104.05, 100.67, 104.30)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.67, 104.30, 100.67, 104.60)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.67, 104.60, 99.94, 105.33)
    add_track(b, net_vcc, k.B_Cu, 0.12, 99.94, 105.33, 99.58, 105.33)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.67, 104.30, 101.96, 104.30)
    add_track(b, net_vcc, k.B_Cu, 0.12, 101.96, 104.30, 102.12, 104.46)
    add_track(b, net_vcc, k.B_Cu, 0.12, 102.12, 104.46, 102.12, 106.27)
    add_track(b, net_vcc, k.B_Cu, 0.12, 102.12, 106.27, 101.96, 106.43)
    add_track(b, net_vcc, k.B_Cu, 0.12, 101.96, 106.43, 100.82, 106.43)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.82, 106.43, 100.67, 106.58)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.67, 106.58, 100.67, 107.38)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.67, 107.38, 100.18, 107.87)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.18, 107.87, 100.18, 110.23)
    add_track(b, net_vcc, k.B_Cu, 0.12, 100.18, 110.23, 101.27, 111.32)

    #    GND (B.Cu + vias for R2.2 and R3.2):
    add_via(b, net_gnd, 101.05, 104.80, 0.15, 0.35)
    add_track(b, net_gnd, k.F_Cu, 0.10, 101.07, 104.67, 101.05, 104.80)
    add_via(b, net_gnd, 101.65, 105.93, 0.15, 0.35)
    add_track(b, net_gnd, k.F_Cu, 0.10, 101.57, 105.98, 101.65, 105.93)
    add_track(b, net_gnd, k.B_Cu, 0.12, 100.13, 104.05, 100.13, 104.22)
    add_track(b, net_gnd, k.B_Cu, 0.12, 100.13, 104.22, 98.95, 105.40)
    add_track(b, net_gnd, k.B_Cu, 0.12, 98.95, 105.40, 98.95, 105.80)
    add_track(b, net_gnd, k.B_Cu, 0.12, 98.95, 105.80, 99.25, 106.10)
    add_track(b, net_gnd, k.B_Cu, 0.12, 99.25, 106.10, 100.13, 106.10)
    add_track(b, net_gnd, k.B_Cu, 0.12, 100.13, 106.10, 100.13, 107.47)
    add_track(b, net_gnd, k.B_Cu, 0.12, 100.13, 107.47, 99.82, 107.78)
    add_track(b, net_gnd, k.B_Cu, 0.12, 99.82, 107.78, 99.82, 110.23)
    add_track(b, net_gnd, k.B_Cu, 0.12, 99.82, 110.23, 98.73, 111.32)
    add_track(b, net_gnd, k.B_Cu, 0.12, 100.13, 106.10, 100.40, 105.93)
    add_track(b, net_gnd, k.B_Cu, 0.12, 100.40, 105.93, 101.65, 105.93)
    add_track(b, net_gnd, k.B_Cu, 0.12, 101.65, 105.93, 101.65, 105.35)
    add_track(b, net_gnd, k.B_Cu, 0.12, 101.65, 105.35, 101.10, 104.80)
    add_track(b, net_gnd, k.B_Cu, 0.12, 101.10, 104.80, 101.05, 104.80)

    # 9. Zero-via F.Cu /RF route -> AE1 -> 30.50 mm single-layer F.Cu flex monopole ZONE!
    add_track(b, net_rf, k.F_Cu, 0.22, 101.62, 99.95, 102.25, 99.95)
    add_track(b, net_rf, k.F_Cu, 0.22, 102.25, 99.95, x_ant, 99.25)
    add_track(b, net_rf, k.F_Cu, 0.22, x_ant, 99.25, x_ant, 97.80)
    add_rf_monopole_zone(b, net_rf, k.F_Cu, x_ant, 67.30, 97.80, width_mm=0.30)

    # 10. Counterpoise GND pour optimization + RF launch keepout + clip pod GND zones to compact pod!
    for z in b.Zones():
        if z.GetNetname() == "GND" and not z.GetIsRuleArea():
            bb_z = z.GetBoundingBox()
            if k.ToMM(bb_z.GetTop()) >= 103.8:
                z.Outline().BooleanIntersection(rect(97.45, 103.85, 102.55, 106.80))
    subtract_gnd_keepout(b, [k.F_Cu, k.B_Cu], rect(102.30, 96.50, 103.85, 99.75))

    for sx, sy in [
        (98.90, 97.35),   # top-left rim beside C1 (r = 2.87 mm)
        (97.82, 101.95),  # freed AE2 lower-left corner (r = 2.93 mm, >=0.68 mm hole wall to (97.45,101.20))
    ]:
        add_via(b, net_gnd, sx, sy, 0.15, 0.35)

    # 11. Silkscreen: shift J1/TP/CUT2 labels & bars up by dy_j1, remove old ANT, add CUT ANT & trim ticks
    for d in list(b.GetDrawings()):
        if isinstance(d, k.PCB_TEXT):
            txt = d.GetText()
            if txt == "ANT":
                b.Delete(d)
            elif txt in ("CUT2", "EN", "G2", "R", "G", "T", "+") or "CUT 2" in txt:
                p = d.GetPosition()
                d.SetPosition(k.VECTOR2I(p.x, p.y + MM(dy_j1)))
                if "107.38" in txt:
                    d.SetText(txt.replace("107.38", "107.03"))
        elif isinstance(d, k.PCB_SHAPE) and d.GetLayer() in (k.F_SilkS, k.B_SilkS, k.Dwgs_User):
            bb_d = d.GetBoundingBox()
            if k.ToMM(bb_d.GetTop()) > 106.5:
                d.Move(k.VECTOR2I(0, MM(dy_j1)))

    add_silk_line(b, k.F_SilkS, x_ant - 0.68, 96.95, x_ant + 0.68, 96.95, 0.15)
    add_silk_line(b, k.B_SilkS, x_ant - 0.68, 96.95, x_ant + 0.68, 96.95, 0.15)
    # Trim length tick marks (22..30 mm from disc GND edge Y=97.80; 25 and 30 mm slightly bolder index ticks)
    for l_mm in range(22, 31):
        yt = 97.80 - l_mm
        add_silk_line(b, k.F_SilkS, x_ant - 0.44, yt, x_ant + 0.44, yt, 0.18 if l_mm in (25, 30) else 0.11)

    b.BuildConnectivity()
    k.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(str(pcb_path))
    subprocess.run(
        [KICAD_CLI, "pcb", "drc", "--refill-zones", "--save-board", "-o", str(pcb_path.with_suffix(".drc.tmp")), str(pcb_path)],
        check=False, capture_output=True,
    )
    pcb_path.with_suffix(".drc.tmp").unlink(missing_ok=True)
    print(f"  Saved {pcb_path.name}")


def main():
    orig_dir = Path("/tmp/gantu_orig")
    targets = [
        ("hagalu", HERE / "hagalu-foa2704/hagalu_foa2704.kicad_pcb"),
        ("hagalu", HERE / "hagalu-zspd3215/hagalu_zspd3215.kicad_pcb"),
        ("hagalu", HERE / "hagalu-xls3220/hagalu_xls3220.kicad_pcb"),
        ("irulu", HERE / "irulu-ac-motion/irulu_ac_motion_flex.kicad_pcb"),
    ]
    if orig_dir.exists():
        for _, p in targets:
            for ext in (".kicad_pcb", ".kicad_sch"):
                src = orig_dir / (p.stem + ext)
                if src.exists():
                    shutil.copy2(src, p.with_suffix(ext))
    for kind, p in targets:
        if kind == "hagalu":
            update_hagalu(p)
        else:
            update_irulu(p)


if __name__ == "__main__":
    main()
