# Compact Irulu block plan

![Earlier compact study and the new block plan at the same scale, with planned routes](block-plan.svg)

This [KiCad project](irulu_337_flex.kicad_pro) places all ten parts by function around the IN100 before any routing. The [earlier compact study](../irulu-monopole/README.md) is unchanged. This board has placement, outline, neck, head, panel tabs and cut mark only. It has no copper routing or zones. KiCad reports no layout violations, no schematic mismatches and no ERC errors. The 30 open connections are the unrouted nets.

| After trimming | Width | Height | Area | Longest span |
|---|---:|---:|---:|---:|
| Earlier compact study | 7.58 mm | 7.26 mm | 45.6 mm² | 8.84 mm |
| New block plan | 6.83 mm | 6.97 mm | 45.9 mm² | 9.03 mm |

**Blocks.** Each group sits on the IN100 side that carries its pins:

- **Left top:** Y1 at XO pins 1–2. XO_P runs straight to pin 2. XO_N wraps over Y1 and enters pin 1 from above.
- **Left below Y1:** SW1, in the strip beside the five unused IN100 pins.
- **Top:** C1 at the top left. R1 sits over EN pin 18 and VCC pin 17. The positive wire land is on the top rim.
- **Right:** AE1 sits 0.80 mm from RF pin 16, set 0.35 mm in from the rim. C4 is at pin 13. C2 is in the top-right pocket.
- **Bottom:** R3 next to the SW1 contact. C3 and R2 at GPIO2 pin 10.

All foreign-net pads are at least 0.250 mm apart. The study had 19 pairs closer than that, down to 0.140 mm, mostly C4 and Y1 against IN100 pins. Pads closer than 0.70 mm merge into one coverlay window at JLC's 0.50 mm minimum web. There are 39 such pairs here and 42 in the study, so coverlay windows still need review.

**Outline.** A circle loses for this part set. The 2.90 mm C1 and 2.00 mm SW1 fit only where a circle's chord is long. The best circle found was Ø8.51 mm. Even an ideal arrangement needs about Ø8.1 mm, or 51 mm². The rounded square takes the bounding box of all copper and planned routes plus 0.30 mm. Each corner gets the largest radius that keeps 0.30 mm clearance: 0.56, 0.44, 0.78 and 1.22 mm. The 337 cell axis is 0.56 mm left of and 0.51 mm above the IN100 centre. The cut is at board Y = 103.85 mm, 0.25 mm into the 1.80 mm neck.

**Routing plan.** The [planned vias and routes](block-plan.json) sized the outline. Placement is relative to the IN100 centre at board (100.00, 100.65).

- **Must hop to the rear:** IN100 VCC pins 17 and 13 sit on either side of RF pin 16, so any VCC link between them crosses the RF line on the front. That rear VCC trace runs from C1 under its body, along the top and down the right edge outside AE1, to C4. This keeps the rear ground under the RF trace and AE1 joined to the cell negative.
- **Front VCC:** C1 feeds SW1 down the left edge.
- **Enable:** EN leaves pin 18 through one via. It runs on the rear to C2 and down the left to TP2.
- **Programming lines:** RXD and TXD drop through vias under pins 8 and 9. That frees the front bottom edge for the GPIO2 trunk from R3 to C3 and pin 10.
- **Via count:** 11 planned body vias plus the IN100 pad vias. The study has 13 plus four pad vias.
- **Pad vias and the washer:** keep IN100 pad vias outside the Ø0.90 mm washer aperture at the cell axis. Expect to omit the upper-left one.

**Changes from the study files.** BT1 uses [Cell_337_NegPad2mm_FrontLand](insect_tag.pretty/Cell_337_NegPad2mm_FrontLand.kicad_mod). It keeps the Ø2.60 mm rear negative land with its Ø2.00 mm opening and moves the positive wire land to the top rim. It has no rear positive copper. The optional ground pad AE2 moved to the underside at the lower left, outside the cell. The body silkscreen marks were removed.

**Open before release.** Both Y1 ground pads are boxed in by the crystal traces, SW1 and the VCC edge trace. Ground them through a via-in-pad, or rely on the crystal lid joining the two pads after checking the datasheet. Route the board, then rerun the retained-connectivity and coverlay checks. Ask JLC to review how the coverlay windows are processed around the IN100, Y1 and SW1.

Redraw the figure from the repository root with KiCad’s Python:

```sh
python3 flex100/studies/irulu-compact/draw-block-plan.py
```
