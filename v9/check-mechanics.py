#!/usr/bin/env python3
"""Check 337 bond clearances and the two Hagalu flex bends with KiCad's pcbnew."""

import argparse
import math
from pathlib import Path

import pcbnew


V9 = Path(__file__).resolve().parent
# Renata 337MF OEM Rev. 07 (2019), dimensioned minimum contact diameter.
NEGATIVE_CAP_RADIUS = 1.30
CELL_ALIGNMENT = 0.15
WASHER_HOLE_RADIUS = 0.90
POSITIVE_MASK_WEB = 0.10
# Contact circle for the stripped positive lead, relative to the rear 337 pad.
IRULU_WIRE_OFFSET = (2.18, -2.15)
IRULU_WIRE_DIAMETER = .15
FOLDS = (
    ("square", 95.05, 99.38, 105.23, 7.24, 2),
    ("rect", 100.11, 104.44, 115.55, 4.82, 1),
)


def point(vector):
    return pcbnew.ToMM(vector.x), pcbnew.ToMM(vector.y)


def front_mask_shape(pad, extra=0):
    shape = pcbnew.SHAPE_POLY_SET()
    expansion = pad.GetSolderMaskExpansion(pcbnew.F_Mask) + pcbnew.FromMM(extra)
    pad.TransformShapeToPolygon(shape, pcbnew.F_Cu, expansion, 500, pcbnew.ERROR_OUTSIDE)
    return shape


def check_cell(source=V9 / "irulu-337" / "irulu_v9_337.kicad_pcb", *, flex_coverlay=False):
    if flex_coverlay:
        return check_flex_cell(source)
    board = pcbnew.LoadBoard(str(source))
    cell = board.FindFootprintByReference("BT1")
    center = point(cell.GetPosition())
    negative = cell.FindPadByNumber("2")
    assert negative.GetNetname() == "GND" and negative.IsOnLayer(pcbnew.B_Mask)
    assert point(negative.GetPosition()) == center
    assert negative.GetShape() == pcbnew.PAD_SHAPE_CIRCLE
    opening = point(negative.GetSize())[0] / 2 + pcbnew.ToMM(negative.GetSolderMaskExpansion(pcbnew.B_Mask))
    assert opening < WASHER_HOLE_RADIUS
    margin = NEGATIVE_CAP_RADIUS - CELL_ALIGNMENT - WASHER_HOLE_RADIUS
    assert margin > 0

    antenna = board.FindFootprintByReference("AE1")
    positive = cell.FindPadByNumber("1")
    for pad, net in ((positive, "VCC"), (antenna.FindPadByNumber("1"), "/RF")):
        assert pad.GetNetname() == net
        assert pad.IsOnLayer(pcbnew.F_Cu) and pad.IsOnLayer(pcbnew.F_Mask)

    exposed_bottom = [
        (fp.GetReference(), pad.GetNumber())
        for fp in board.GetFootprints() for pad in fp.Pads() if pad.IsOnLayer(pcbnew.B_Mask)
    ]
    assert exposed_bottom == [("BT1", "2")], f"Unexpected bottom mask openings {exposed_bottom}"
    vias = [item for item in board.GetTracks() if isinstance(item, pcbnew.PCB_VIA)]
    assert all(via.IsTented(False) for via in vias), "Irulu has an exposed underside via"
    keepout = front_mask_shape(positive, POSITIVE_MASK_WEB)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if not pad.IsOnLayer(pcbnew.F_Mask) or pad.m_Uuid == positive.m_Uuid:
                continue
            overlap = pcbnew.SHAPE_POLY_SET(keepout)
            overlap.BooleanIntersection(front_mask_shape(pad))
            assert overlap.Area() == 0, (
                f"Insufficient mask web from BT1.1 to {footprint.GetReference()}.{pad.GetNumber()}"
            )
    print(f"The retained Irulu body has one underside land opening. All {len(vias)} board vias are tented. "
          f"The washer opening stays {margin:.2f} mm inside the negative cap at maximum placement error. "
          f"The positive land has at least {POSITIVE_MASK_WEB:.2f} mm of solder-mask web.")


def mask_aperture(pad, layer, growth):
    outline = pcbnew.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(outline, layer, growth, 100, pcbnew.ERROR_OUTSIDE)
    return outline


def gap_mm(a, b):
    """Edge-to-edge distance between filled KiCad shapes on the same layer."""
    if pcbnew.SHAPE.Collide(a, b, 0):
        return 0.
    lower, upper = 0, pcbnew.FromMM(1)
    while not pcbnew.SHAPE.Collide(a, b, upper):
        upper *= 2
    while upper - lower > 100:
        middle = (upper + lower) // 2
        if pcbnew.SHAPE.Collide(a, b, middle):
            upper = middle
        else:
            lower = middle
    return pcbnew.ToMM((lower + upper) // 2)


def check_flex_cell(source):
    board = pcbnew.LoadBoard(str(source))
    pours = [z for z in board.Zones() if not z.GetIsRuleArea()]
    assert pours and all(z.IsFilled() and not z.NeedRefill() for z in pours), "Refill and save the board before measuring"
    cell = board.FindFootprintByReference("BT1")
    pads = [(f.GetReference(), p) for f in board.GetFootprints() for p in f.Pads()]
    vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    front, back = pcbnew.F_Cu, pcbnew.B_Cu
    fm, bm = pcbnew.F_Mask, pcbnew.B_Mask
    mark_y = [point(d.GetPosition())[1] for d in board.GetDrawings()
              if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.Dwgs_User
              and (d.GetText() == "CUT" or d.GetText().startswith("TAIL CUT"))]
    assert len(mark_y) == 1, "Expected one Irulu trim mark"
    cut, = mark_y
    neg, = [p for p in cell.Pads() if p.GetNumber() == "2"]
    pos_top, = [p for p in cell.Pads() if p.GetNumber() == "1" and p.IsOnLayer(front)]
    pos_bottom, = [p for p in cell.Pads() if p.GetNumber() == "1" and p.IsOnLayer(back)]
    center = point(neg.GetPosition())
    assert center == point(cell.GetPosition()) and neg.GetShape() == pcbnew.PAD_SHAPE_CIRCLE
    assert point(neg.GetSize()) == (2.60, 2.60), "Expected the original Ø2.60 battery copper"
    assert neg.GetNetname() == "GND" and neg.IsOnLayer(back) and neg.IsOnLayer(bm)
    assert not neg.IsOnLayer(pcbnew.B_Paste)
    assert pos_top.GetNetname() == pos_bottom.GetNetname() == "VCC"
    assert pos_top.IsOnLayer(fm) and not pos_top.IsOnLayer(pcbnew.F_Paste)
    assert not pos_bottom.IsOnLayer(bm) and not pos_bottom.IsOnLayer(pcbnew.B_Paste)
    assert all(v.IsTented(False) for v in vias), "A via requests an independent rear opening"
    assert [(r, p.GetNumber()) for r, p in pads if p.IsOnLayer(bm)
            and not (r == "J1" and point(p.GetPosition())[1] > cut)] == [("BT1", "2")]
    graphics = list(board.GetDrawings()) + [g for f in board.GetFootprints() for g in f.GraphicalItems()]
    assert not any(g.GetLayer() == bm for g in graphics), "Unreviewed free rear-mask graphic"

    # The existing VCC via physically bridges these two battery lands. The front window
    # exposes that same-net via from above even if it has no separate mask aperture.
    bridge = [v for v in vias if v.GetNetname() == "VCC"
              and pos_top.GetEffectiveShape(front).Collide(v.GetEffectiveShape(front), 0)
              and pos_bottom.GetEffectiveShape(back).Collide(v.GetEffectiveShape(back), 0)]
    assert len(bridge) == 1, "The pilot VCC via must connect both positive lands"
    pilot_offset = (1.95, -2.30)  # Measured from the negative battery pad to the original V1 VCC via.
    expected_via = tuple(c + offset for c, offset in zip(center, pilot_offset))
    assert math.dist(point(bridge[0].GetPosition()), expected_via) <= .001, "The battery connection moved from the pilot via"

    # The operator tacks the stripped lead to the outer end of the oval. Check
    # the full contact disc against the actual copper, opening and via bore.
    wire_xy = tuple(a + b for a, b in zip(center, IRULU_WIRE_OFFSET))
    wire_ctr = pcbnew.VECTOR2I(*(pcbnew.FromMM(v) for v in wire_xy))
    wire = pcbnew.SHAPE_CIRCLE(wire_ctr, pcbnew.FromMM(IRULU_WIRE_DIAMETER/2))
    wire_webs = []
    for margin in (0, pos_top.GetSolderMaskExpansion(fm)):
        profile = pcbnew.SHAPE_POLY_SET()
        pos_top.TransformShapeToPolygon(profile, front, margin, 100, pcbnew.ERROR_INSIDE)
        assert profile.OutlineCount() == 1 and profile.Contains(wire_ctr), "Wire target lies outside the positive land"
        radius = math.sqrt(profile.COutline(0).SquaredDistance(wire_ctr, True)) / 1e6
        wire_webs.append(radius - IRULU_WIRE_DIAMETER/2)
    cap_pad = board.FindFootprintByReference("C1").FindPadByNumber("1")
    assert cap_pad.GetNetname() == "VCC"
    cap_gap = gap_mm(wire, cap_pad.GetEffectiveShape(front))
    hole_gap = gap_mm(wire, bridge[0].GetEffectiveHoleShape())
    assert min(wire_webs) >= .020, "Insufficient copper or coverlay opening at the soldering target"
    assert cap_gap >= .60 and hole_gap >= .040, "Positive wire target too close to C1 or the nominal via bore"
    print(f"Ø{IRULU_WIRE_DIAMETER:.2f} lead contact at ({wire_xy[0]:.2f}, {wire_xy[1]:.2f}): "
          f"{cap_gap:.4f} mm to C1.1, {hole_gap:.4f} mm to the nominal via bore, "
          f"{min(wire_webs):.4f} mm inside the copper and coverlay opening.")

    for name, net in (("AE1", "/RF"), ("AE2", "GND")):
        p = board.FindFootprintByReference(name).FindPadByNumber("1")
        assert p.GetNetname() == net and p.IsOnLayer(front) and p.IsOnLayer(fm)
        assert not p.IsOnLayer(pcbnew.F_Paste), f"{name} is a hand-soldered land"

    # Washer-to-PCB centering and cell-to-washer centering concern different interfaces.
    washer_radius, bore_radius, washer_alignment = 2.55, .45, .10
    active_radius = bore_radius + washer_alignment
    outline = pcbnew.SHAPE_POLY_SET()
    assert board.GetBoardPolygonOutlines(outline, False) and outline.OutlineCount() == 1
    assert outline.Contains(neg.GetPosition())
    rim = outline.COutline(0)
    nearest_edge = pcbnew.ToMM(math.sqrt(rim.SquaredDistance(neg.GetPosition(), True)))
    board_margin = min(nearest_edge, cut - .15 - center[1]) - washer_radius - washer_alignment
    assert board_margin >= 0, f"Washer extends past retained board by {-board_margin:.3f} mm"
    cap_margin = NEGATIVE_CAP_RADIUS - CELL_ALIGNMENT - bore_radius
    assert cap_margin > 0
    assert washer_radius >= 2.40 + CELL_ALIGNMENT - 1e-9, "Washer must cover a 4.80 mm cell at the allowed offset"

    rear_ap = mask_aperture(neg, back, neg.GetSolderMaskExpansion(bm))
    opening_radius = point(neg.GetSize())[0]/2 + pcbnew.ToMM(neg.GetSolderMaskExpansion(bm))
    assert abs(opening_radius-1.) < 1e-6 and active_radius < opening_radius, "Expected Ø2.00 rear contact opening"
    bore_gaps = [(math.dist(point(v.GetPosition()), center) - pcbnew.ToMM(v.GetDrillValue())/2,
                  v.GetNetname()) for v in vias]
    center_shape = pcbnew.SHAPE_CIRCLE(neg.GetPosition(), 0)
    bore_gaps.extend((gap_mm(center_shape, p.GetEffectiveHoleShape()), p.GetNetname())
                     for _, p in pads if p.GetDrillSize().x > 0)
    nearest_bore = min(d for d, _ in bore_gaps)
    assert nearest_bore > active_radius, "Drill intersects possible adhesive footprint"
    # JLC publishes ±0.08 mm finished hole diameter. Request ≤0.075 mm
    # radial hole-center error in the quote; their FPC table does not specify it.
    drill_budget = nearest_bore - active_radius - .08/2 - .075
    assert drill_budget > 0, "Bore size/position tolerance can enter the active adhesive footprint"
    exposed_bores = [net for d, net in bore_gaps if d < opening_radius]
    assert all(net == neg.GetNetname() for net in exposed_bores), "Foreign-net hole in rear opening"

    copper_web = .15
    # The front VCC wire pad uses JLC's 0.10 mm per-edge expansion in this check.
    # The rear battery has a deliberately contracted custom window, separately agreed with CAM.
    front_ap = mask_aperture(pos_top, front, max(pcbnew.FromMM(.10), pos_top.GetSolderMaskExpansion(fm)))
    for land, layer, opening in ((pos_top, front, front_ap), (neg, back, rear_ap)):
        copper = [(r+"."+p.GetNumber(), p.GetEffectiveShape(layer))
                  for r, p in pads if p.IsOnLayer(layer) and p.GetNetCode() != land.GetNetCode()]
        tracks = [(("via " if isinstance(t, pcbnew.PCB_VIA) else "trace ")+t.GetNetname(), t.GetEffectiveShape(layer))
                  for t in board.GetTracks() if t.IsOnLayer(layer) and t.GetNetCode() != land.GetNetCode()]
        planes = [(z.GetNetname(), z.GetFilledPolysList(layer)) for z in pours
                  if z.IsOnLayer(layer) and z.GetNetCode() != land.GetNetCode()
                  and z.GetFilledPolysList(layer).OutlineCount()]
        for kind, items in (("land", copper), ("track/via", tracks), ("plane", planes)):
            if not items:
                continue
            distance, name = min((gap_mm(opening, shape), name) for name, shape in items)
            assert distance > 0, f"Foreign {kind} {name} enters BT1.{land.GetNumber()} opening"
            if kind == "track/via" or (land == pos_top and kind == "plane"):
                assert distance >= copper_web-.0001, f"BT1.{land.GetNumber()} to {name} below {copper_web} mm"
            print(f"BT1.{land.GetNumber()} to nearest foreign {kind} {name}: {distance:.4f} mm")

    same, foreign = [], []
    for r, p in pads:
        if not p.IsOnLayer(fm) or p.m_Uuid == pos_top.m_Uuid:
            continue
        ap = mask_aperture(p, front, max(pcbnew.FromMM(.10), p.GetSolderMaskExpansion(fm)))
        d = gap_mm(front_ap, ap)
        (same if p.GetNetCode() == pos_top.GetNetCode() else foreign).append((d, r+"."+p.GetNumber()))
    other_web, name = min(foreign)
    assert other_web >= .50-.0001, f"Positive bond to foreign {name} mask web {other_web:.4f} mm < 0.50 mm"
    shared = ", ".join(name for d, name in sorted(same) if d < .50) or "none"
    print(f"Top VCC accesses covered rear positive through {point(bridge[0].GetPosition())}. "
          f"Same-net windows within 0.50 mm: {shared}. Closest foreign window {name}: {other_web:.4f} mm.")
    print(f"Ø{opening_radius*2:.2f} rear GND opening; Ø{bore_radius*2:.2f} washer ID. "
          f"{len(exposed_bores)} GND drill(s) in larger window, all outside active bond by ≥{nearest_bore-active_radius:.3f} mm nominal, "
          f"or {drill_budget:.3f} mm after diameter and requested drill-center allowances. "
          f"Negative cap margin {cap_margin:.3f} mm; washer-to-retained-laminate margin {board_margin:.3f} mm.")


def touches_band(low, high, start, end):
    return high > start and low < end


def check_fold(variant, start, end, cut, width, diode_columns):
    stem = f"hagalu_v9_fold_{variant}"
    source = V9 / f"hagalu-fold-{variant}" / f"{stem}.kicad_pcb"
    board = pcbnew.LoadBoard(str(source))
    footprints = list(board.GetFootprints())
    diodes = [fp for fp in footprints if fp.GetReference().startswith("PD")]
    assert len(diodes) == 6 and len({fp.GetX() for fp in diodes}) == diode_columns

    outline = pcbnew.SHAPE_POLY_SET()
    assert board.GetBoardPolygonOutlines(outline, False) and outline.OutlineCount() == 1
    ring = outline.COutline(0)
    corners = [point(ring.CPoint(i)) for i in range(ring.PointCount())]
    body = [x for x, y in corners if y <= cut]
    left, right = min(body), max(body)
    assert math.isclose(right - left, width, abs_tol=0.005)
    assert all(x in (left, right) for x, y in corners if y < cut)

    for footprint in footprints:
        for pad in footprint.Pads():
            box = pad.GetBoundingBox()
            assert not touches_band(pcbnew.ToMM(box.GetTop()), pcbnew.ToMM(box.GetBottom()), start, end), (
                f"{variant} {footprint.GetReference()}.{pad.GetNumber()} touches the bend"
            )

    crossings = []
    for item in board.GetTracks():
        if isinstance(item, pcbnew.PCB_VIA):
            radius = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) / 2
            y = point(item.GetPosition())[1]
            assert not touches_band(y - radius, y + radius, start, end), f"{variant} via touches the bend"
            continue
        x1, y1 = point(item.GetStart())
        x2, y2 = point(item.GetEnd())
        radius = pcbnew.ToMM(item.GetWidth()) / 2
        bottom, top = sorted((y1, y2))
        if touches_band(bottom - radius, top + radius, start, end):
            assert item.GetLayer() == pcbnew.F_Cu and x1 == x2 and bottom < start < end < top
            crossings.append(item.GetNetname())
    assert sorted(crossings) == ["GND", "VCC"]
    for zone in board.Zones():
        box = zone.GetBoundingBox()
        assert not touches_band(pcbnew.ToMM(box.GetTop()), pcbnew.ToMM(box.GetBottom()), start, end)

    radius = (end - start) / math.pi
    span = max(start - min(y for _, y in corners), cut - end)
    print(f"Hagalu {variant} {width:.2f} × {span + radius:.2f} mm folded in plan, "
          f"{end - start:.2f} mm bend developed length")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--irulu-flex", type=Path, help="check the specified Irulu PCB with JLC flex coverlay rules")
    args = parser.parse_args()
    if args.irulu_flex:
        check_cell(args.irulu_flex, flex_coverlay=True)
    else:
        check_cell()
        for fold in FOLDS:
            check_fold(*fold)
