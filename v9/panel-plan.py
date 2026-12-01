#!/usr/bin/env python3
"""Lay out 20 copies of each saved tag on a proposed JLC assembly carrier."""

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Optional

import pcbnew


V9 = Path(__file__).resolve().parent
UNITS = 20
ORDER_PANELS = 5
RAIL = 5
RAIL_GAP = 2
MIN_PANEL = 72  # Leave 2 mm above the published 70 mm assembly minimum.
FLEX_SHEET = (234, 490)


@dataclass(frozen=True)
class Profile:
    source: str
    title: str
    tile_gap: float
    spine: float
    body_bridge: float
    tail_bridge: float
    flex: bool
    body_bridge_at_mm: Optional[float] = None


def board_outline(path):
    board = pcbnew.LoadBoard(str(path))
    shape = pcbnew.SHAPE_POLY_SET()
    if not board or not board.GetBoardPolygonOutlines(shape, False) or shape.OutlineCount() != 1:
        raise ValueError(f"{path.name} must have one closed outline")
    outline = shape.COutline(0)
    points = [tuple(pcbnew.ToMM(c) for c in outline.CPoint(i)) for i in range(outline.PointCount())]
    return points


def fit(width, height, profile):
    def panel_dimension(value):
        return max(MIN_PANEL, 2 * math.ceil(value / 2))

    def fit_grid(columns):
        rows = UNITS // columns
        # A vertical spine with 0.8 mm of laser or routing space on both sides.
        pitch_gap = max(profile.tile_gap, profile.spine + 2 * 0.8)
        panel_w = panel_dimension(2 * (RAIL + RAIL_GAP) + columns * width + (columns - 1) * pitch_gap)
        panel_h = panel_dimension(2 * (RAIL + RAIL_GAP) + rows * height + (rows - 1) * profile.tile_gap)
        if panel_w <= 234 and panel_h <= 234:
            return (panel_w, panel_h, columns, rows)

    grids = [fit_grid(cols) for cols in range(1, UNITS + 1) if UNITS % cols == 0]

    def score(grid):
        w, h, _, _ = grid
        x, y = FLEX_SHEET
        sheet_yield = max(((x + 2) // (w + 2)) * ((y + 2) // (h + 2)),
                          ((x + 2) // (h + 2)) * ((y + 2) // (w + 2))) if profile.flex else 0
        return w * h, -sheet_yield, max(w, h)

    return min((grid for grid in grids if grid), key=score)


def sides_at(outline, y):
    vertices = outline[1:] + outline[:1]
    hits = [
        x1 + (x2 - x1) * (y - y1) / (y2 - y1)
        for (x1, y1), (x2, y2) in zip(outline, vertices)
        if (y1 <= y < y2) or (y2 <= y < y1)
    ]
    if len(hits) != 2:
        raise ValueError(f"Bridge at board Y={y:.3f} does not meet two outline edges")
    return sorted(hits)


def plan(profile):
    points = board_outline(V9 / profile.source)
    x0 = min(p[0] for p in points)
    y0 = min(p[1] for p in points)
    outline = [(x - x0, y - y0) for x, y in points]
    width = max(p[0] for p in outline)
    height = max(p[1] for p in outline)
    panel_w, panel_h, cols, rows = fit(width, height, profile)
    span_x = panel_w - 2 * (RAIL + RAIL_GAP)
    x_gap = (span_x - cols * width) / (cols - 1) if cols > 1 else 0
    spine = max(profile.spine, x_gap - 2 * 1.1)
    start_y = (panel_h - rows * height - (rows - 1) * profile.tile_gap) / 2
    start_x = RAIL + RAIL_GAP if cols > 1 else (panel_w - width) / 2
    spines = [start_x + (col + 1) * width + (col + .5) * x_gap for col in range(cols - 1)]
    body_bridge_y = profile.body_bridge_at_mm if profile.body_bridge_at_mm is not None else height * .34
    units = []
    for row in range(rows):
        for col in range(cols):
            x = start_x + col * (width + x_gap)
            y = start_y + row * (height + profile.tile_gap)
            left = RAIL if col == 0 else spines[col - 1] + spine / 2
            right = panel_w - RAIL if col == cols - 1 else spines[col] - spine / 2
            bridges = []
            # Support the permanent body and the removable tail independently.
            for along, bridge_width in ((body_bridge_y, profile.body_bridge),
                                        (height - 1.7, profile.tail_bridge)):
                a, b = sides_at(outline, along)
                bridges.extend([
                    [left - .15, x + a + .30, y + along, bridge_width],
                    [x + b - .30, right + .15, y + along, bridge_width],
                ])
            local_fiducial = None
            if profile.flex:
                local_fiducial = [3.85 if col == 0 else spines[col - 1], y + 2.8]
            units.append({
                "unit": row * cols + col + 1, "origin": [x - x0, y - y0],
                "top_left": [x, y], "bridges": bridges, "local_fiducial": local_fiducial,
            })

    return {
        "board": profile.source, "panel_mm": [panel_w, panel_h], "unit_mm": [width, height],
        "columns": cols, "rows": rows, "panels": ORDER_PANELS, "tags": UNITS * ORDER_PANELS,
        "rail_mm": RAIL, "board_spacing_mm": [x_gap, profile.tile_gap],
        "spine_width_mm": spine, "spines_x": spines, "outline": outline, "units": units,
        "fiducials": [[9, 3.85], [panel_w - 3.85, 3.85], [3.85, panel_h - 3.85],
                      [panel_w - 3.85, panel_h - 3.85]],
        "tooling": [[2.3, 2.3], [panel_w - 9, 2.3], [2.3, panel_h - 9], [panel_w - 9, panel_h - 2.3]],
    }


def draw(data, title):
    w, h = data["panel_mm"]
    rail = data["rail_mm"]
    path = " ".join(f"{x:.4f},{y:.4f}" for x, y in data["outline"])
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{(w + 8) * 12}" height="{(h + 14) * 12}"'
        f' viewBox="-4 -10 {w + 8} {h + 14}">',
        f'<rect x="-4" y="-10" width="{w + 8}" height="{h + 14}" fill="#f3f5f7"/>',
        f'<text x="0" y="-5.5" font-size="2.6" font-family="sans-serif" fill="#162333">{title}</text>',
        f'<text x="0" y="-2.1" font-size="1.8" font-family="sans-serif" fill="#33485c">'
        f'{w} × {h} mm · {data["columns"]} × {data["rows"]} · 20 per panel</text>',
        f'<path fill="#405368" fill-rule="evenodd" d="M0 0H{w}V{h}H0Z'
        f' M{rail} {rail}H{w - rail}V{h - rail}H{rail}Z"/>',
    ]
    for x in data["spines_x"]:
        d = data["spine_width_mm"]
        svg.append(f'<rect x="{x - d / 2}" y="{rail}" width="{d}" height="{h - 2 * rail}" fill="#405368"/>')
    for unit in data["units"]:
        x, y = unit["top_left"]
        for start, end, at, width in unit["bridges"]:
            svg.append(f'<path d="M{start:.4f} {at:.4f}H{end:.4f}" stroke="#405368" stroke-width="{width}"/>')
        trial = unit["unit"] == data.get("optional_trial", {}).get("unit")
        color = "#975727" if trial else "#2a7867"
        svg.append(f'<polygon points="{path}" transform="translate({x:.4f} {y:.4f})" fill="{color}"/>')
        svg.append(f'<text x="{x + data["unit_mm"][0] / 2}" y="{y + 4}" fill="white" '
                   f'font-size="1.6" text-anchor="middle" font-family="sans-serif">{unit["unit"]:02}</text>')
        if unit["local_fiducial"]:
            fx, fy = unit["local_fiducial"]
            svg.append(f'<circle cx="{fx:.4f}" cy="{fy:.4f}" r=".5" fill="#efb663"/>')
    for x, y in data["fiducials"]:
        svg.append(f'<circle cx="{x}" cy="{y}" r=".5" fill="#efb663"/>')
    for x, y in data["tooling"]:
        svg.append(f'<circle cx="{x}" cy="{y}" r="1" fill="#f3f5f7"/>')
    if "optional_trial" in data:
        svg.append(f'<text x="0" y="{h+3:.2f}" font-family="sans-serif" font-size="1.8" fill="#704320">'
                   'Optional C5 trial at 01 · five trial tags across five panels</text>')
    svg.append("</svg>")
    return "\n".join(svg)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--flex100", action="store_true", help="Plan each of the three single-side flex assembly jobs")
    parser.add_argument("--metal-stiffener", action="store_true", help="Use 3 mm flex board spacing")
    args = parser.parse_args()
    output = args.output or (V9.parent / "flex100/review/panels" if args.flex100 else V9 / "generated-panels")
    output.mkdir(parents=True, exist_ok=True)
    flex_gap = 3 if args.metal_stiffener else 2
    profiles = {
        "hagalu-flex": Profile("hagalu/hagalu_v9_s6.kicad_pcb", "Hagalu S6 flex",
                               flex_gap, 3.2, 1, 1, True),
        # Put the support bridge on the harvesting bank, clear of the bend.
        "hagalu-fold-square": Profile("hagalu-fold-square/hagalu_v9_fold_square.kicad_pcb",
                                     "Hagalu square fold", flex_gap, 3.2, 1, 1, True, 2.8),
        "hagalu-fold-rect": Profile("hagalu-fold-rect/hagalu_v9_fold_rect.kicad_pcb",
                                   "Hagalu rectangular fold", flex_gap, 3.2, 1, 1, True, 2.8),
        "irulu-rigid": Profile("irulu-337/irulu_v9_337.kicad_pcb", "Irulu 337 rigid", 2, 3, 1.5, 2.4, False),
    }
    if args.flex100:
        profiles = {
            "hagalu-fold": Profile("../flex100/hagalu-fold/hagalu_fold.kicad_pcb",
                                    "Hagalu folded · CAM proposal", flex_gap, 3.2, .8, .8, True, 1.97),
            "hagalu-straight": Profile("../flex100/hagalu-straight/hagalu_straight.kicad_pcb",
                                        "Hagalu straight · CAM proposal", flex_gap, 3.2, .8, .8, True, 1.97),
            "irulu": Profile("../flex100/irulu/irulu_337_flex.kicad_pcb",
                             "Irulu motion · CAM proposal", flex_gap, 3.2, .8, .8, True, 2.40),
        }
    for name, profile in profiles.items():
        data = plan(profile)
        if args.flex100 and name.startswith("hagalu"):
            data["optional_trial"] = {"unit": 1, "position": "top left, front view",
                                      "reference": "C5", "trial_jlc": "C77003", "standard_jlc": "C107013",
                                      "trial_tags_per_five_panels": 5}
        (output / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n")
        (output / f"{name}.svg").write_text(draw(data, profile.title) + "\n")
        print(f'{profile.title}  {data["panel_mm"][0]} × {data["panel_mm"][1]} mm  '
              f'{data["columns"]} × {data["rows"]}  {data["tags"]} tags in {data["panels"]} panels')


if __name__ == "__main__":
    main()
