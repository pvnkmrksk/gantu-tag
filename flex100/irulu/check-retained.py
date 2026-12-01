#!/usr/bin/env python3
"""Check connectivity of Irulu pads after clipping both copper faces at the shear line."""

import argparse
from pathlib import Path
import runpy

import pcbnew as k


HERE = Path(__file__).resolve().parent
LAYERS = (k.F_Cu, k.B_Cu)


def retained_region(board, cut):
    bounds = board.GetBoardEdgesBoundingBox()
    polygon = k.SHAPE_POLY_SET()
    polygon.NewOutline()
    for x, y in ((bounds.GetLeft(), bounds.GetTop()), (bounds.GetRight(), bounds.GetTop()),
                 (bounds.GetRight(), cut), (bounds.GetLeft(), cut)):
        polygon.Append(x, y)
    return polygon


def read_copper(board, cut):
    copper, pins, plated = {}, {}, {}

    def add(net, layer, shape):
        copper.setdefault((net, layer), k.SHAPE_POLY_SET()).BooleanAdd(shape)

    for zone in board.Zones():
        if zone.GetIsRuleArea() or not zone.GetNetname():
            continue
        if not zone.IsFilled():
            raise ValueError(f'Refill and save the {zone.GetNetname()} zone before checking the cut.')
        for layer in LAYERS:
            if zone.IsOnLayer(layer):
                add(zone.GetNetname(), layer, zone.GetFilledPolysList(layer))

    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            point, net = pad.GetPosition(), pad.GetNetname()
            if point.y >= cut or not net or not pad.GetNumber():
                continue
            for layer in LAYERS:
                if pad.IsOnLayer(layer):
                    add(net, layer, pad.GetEffectivePolygon(layer))
                    name = f'{footprint.GetReference()}.{pad.GetNumber()}'
                    pins.setdefault(net, []).append((name, layer, point))
            if pad.GetAttribute() == k.PAD_ATTRIB_PTH:
                plated.setdefault(net, []).append(point)

    for item in board.GetTracks():
        net = item.GetNetname()
        if not net:
            continue
        if isinstance(item, k.PCB_VIA) and item.GetPosition().y < cut:
            plated.setdefault(net, []).append(item.GetPosition())
        for layer in LAYERS:
            if item.IsOnLayer(layer):
                shape = k.SHAPE_POLY_SET()
                item.TransformShapeToPolygon(shape, layer, 0, k.FromMM(.0001), k.ERROR_INSIDE)
                add(net, layer, shape)

    keep = retained_region(board, cut)
    for shape in copper.values():
        shape.BooleanIntersection(keep)
    return copper, pins, plated


def disconnected_nets(board, cut_mm):
    copper, pins, plated = read_copper(board, k.FromMM(cut_mm))
    disconnected = {}
    for net, terminals in pins.items():
        parent = {}

        def island(layer, point):
            shape = copper[net, layer]
            index, = (i for i in range(shape.OutlineCount()) if shape.Contains(point, i, 2))
            return layer, index

        def root(node):
            while node in parent:
                node = parent[node]
            return node

        for point in plated.get(net, []):
            front, rear = (root(island(layer, point)) for layer in LAYERS)
            if front != rear:
                parent[front] = rear
        groups = {}
        for name, layer, point in terminals:
            groups.setdefault(root(island(layer, point)), set()).add(name)
        if len(groups) > 1:
            disconnected[net] = list(groups.values())
    return disconnected


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', nargs='?', type=Path,
                        default=HERE.parent/'studies/irulu-monopole/irulu_337_flex.kicad_pcb')
    board = k.LoadBoard(str(parser.parse_args().board))
    trim = runpy.run_path(str(HERE/'draw-pilot-comparison.py'))['trim'](board, False)
    passed = True
    for offset in (-.15, 0., .15):
        cut = trim + offset
        open_nets = disconnected_nets(board, cut)
        print(f'Cut at {cut:.2f} mm: {len(open_nets)} disconnected retained nets')
        for net, groups in open_nets.items():
            print(net, [sorted(group) for group in groups])
        passed = passed and not open_nets
    raise SystemExit(0 if passed else 1)
