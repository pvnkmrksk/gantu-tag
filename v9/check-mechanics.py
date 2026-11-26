#!/usr/bin/env python3
"""Check 337 bond clearances and the two Hagalu flex bends with KiCad's pcbnew."""

import math
from pathlib import Path

import pcbnew


V9 = Path(__file__).resolve().parent
NEGATIVE_CAP_RADIUS = 1.35
CELL_ALIGNMENT = 0.15
WASHER_HOLE_RADIUS = 0.90
POSITIVE_MASK_WEB = 0.10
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


def check_cell():
    source = V9 / "irulu-337" / "irulu_v9_337.kicad_pcb"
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
    print(f"Irulu has one underside opening and {len(vias)} tented vias. "
          f"The washer opening stays {margin:.2f} mm inside the negative cap at maximum placement error. "
          f"The positive land has at least {POSITIVE_MASK_WEB:.2f} mm of solder-mask web.")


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
    check_cell()
    for fold in FOLDS:
        check_fold(*fold)
