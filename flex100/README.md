# Flex batch of 100 per form

> **Batch 1 order.** The [current four-design panel and release checks](panel/README.md) supersede the three-job plan below. The artwork is 109 × 190 mm before JLC adds rails. Four assembled panels give 36 flat Hagalu, 36 foldable Hagalu, 108 standard Irulu and 36 motion Irulu.

![Hagalu strip and the direction of the square fold](hagalu-assembly.svg)

Hagalu retains the fabricated S6 circuit. Its collector contains six TEMD7000 photodiodes in two columns and three rows. The original 1 × 1 mm supervisor sits beside the radio electronics. Each board is 6.40 mm wide through the diode and electronics bays. The two layouts share their placement, antenna launch, programming head and routing. Only the length of the narrow flex waist changes. All three jobs use front-side SMT. [Fabricated v8.3 order](../order/README.md) · [Manufacturing and panel instructions](manufacturing.md)

| Form | Body after trimming | Assembly |
|---|---|---|
| [Hagalu fold](hagalu-fold/hagalu_fold.kicad_pro) | 6.40 × 16.06 mm flat. Ideal flat-fold projection 6.40 × 8.36 mm before bend bulge, adhesive and wires. | Program flat, trim, then form the 1.20 × 1.80 mm waist once. |
| [Hagalu straight](hagalu-straight/hagalu_straight.kicad_pro) | 6.40 × 14.81 mm. | Keep the 1.20 × 0.55 mm waist flat. |
| [Irulu 337](irulu/irulu_337_flex.kicad_pro) | 7.26 × 8.59 mm after trimming, compared with 7.20 × 7.65 mm on the fabricated V1. The round rim grows by 0.03 mm radially. The switch and three 0201 passives sit on the shoulder above the 1.80 mm cut neck. [Same-scale comparison](irulu/pilot-comparison.svg) | Center the negative terminal on the underside contact. Take the insulated positive lead from the front VCC contact and use the original antenna exit. [Mount drawing and instructions](irulu/README.md) |

The [compact Irulu layout](studies/irulu-monopole/README.md) groups C3 and both resistors beside SW1 in the old antenna area. It has a separate positive wire land and one antenna wire at the right edge.

## Form and probe Hagalu

The two 0.15 mm power traces cross the waist on the inside of the fold, 0.25 mm apart edge to edge, under continuous coverlay. The collector back has no exposed metal. The two wire-bond lands on the back of the radio bay reproduce the pilot RF and ground connections. Fit the same antenna as the comparison tag, insulate the roots and lead the wires out opposite edges. Keep the hinge clear of adhesive, stiffeners and wire. [Assembly drawing](hagalu-assembly.svg) · [Pilot antenna instructions](../hagalu/README.md)

Fold the radio behind the collector with all components facing outward. Target contact between the two flat backs, allowing up to 0.10 mm for the adhesive bondline. Wire joints may need local relief. The bend itself can protrude slightly beyond the projected outline. JLC’s ordinary two-layer static bend calls for an inside radius of about 1.16 mm on the modeled 0.116 mm stack. The close fold needs a permanently retained crease qualified for the actual laminate. Have CAM confirm the process and use a sample to check both traces for continuity, the bonded gap and the antenna joints. [JLC bend calculation](https://jlcpcb.com/blog/flex-pcb-bend-radius) · [Epec one-time crease construction](https://blog.epectec.com/flex-rigid-flex-bend-capabilities)

Support the head while programming. J1 has four Ø0.80 mm plated holes at the original 2.54 mm pitch. The smaller Ø0.65 mm contacts are exposed copper on the front. Hagalu brings EN, ADC1, RESET and GPIO2 to these dots. Cut the 2.50 mm neck at the drawing mark after probing. [Probe map and measurement circuits](../docs/flex-sensing.md)

## Parts and measurements

Both Hagalu BOMs specify the pilot **TPS3831G18DQNR, JLC C2066667**. Its typical falling trip is 1.670 V, rising release is approximately 1.687 V and reset release delay is 200 ms. On 30 November JLC had 42 of the original reel code and 50 of the electrically identical short-reel code. A 250-piece short reel can cover both 100-tag jobs and the assembly allowance once received and allocated by JLC. [Stock, purchasing time and compact alternatives](../docs/flex-stock.md) · [Package sizes at the same scale](supervisor-bodies.svg)

All six photodiodes continue harvesting. Under the same load, the time between power-up bursts provides a coarse light proxy. An independent photodiode can also feed ADC1 on the attached debug tail for a calibrated measurement. Irulu carries an omnidirectional motion contact, two resistors and a capacitor on the retained tag. The RAM probe advertises the 24-bit GPIO2 rising-edge count. [Sensing and bench procedure](../docs/flex-sensing.md)

The proposed panel map numbers units from the upper left on the assembly side. The standard Hagalu BOM fits a 100 µF reservoir and a 330 nF C5 on every tag. An optional controlled comparison changes only C5 to 470 nF at position 01 on each proposed 20-up panel. Five panels give 95 reference and five experimental units per form. [Panel map and BOM split](manufacturing.md)

## Verify and rebuild

Run from the repository root with KiCad 10 installed. The geometry checks also use its `pcbnew` Python module. The first command uses the KiCad interpreter bundled on macOS.

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 flex100/check.py
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 v9/panel-plan.py --flex100
python3 flex100/make-review.py
python3 v9/check-stock.py
```

For component-side and underside previews from the saved boards, run `sh v9/render.sh --flex100` with KiCad and ImageMagick installed. It writes one paired PNG for each form alongside the review packages. The Irulu switch footprint has no 3D model. Its body and all three passives appear in the [scaled pilot comparison](irulu/pilot-comparison.svg), which can be regenerated with KiCad’s Python and `flex100/irulu/draw-pilot-comparison.py`.

Pass `--reports /path/to/output` to the first command to retain ERC and DRC reports. It checks the fitted pilot circuit against both flex designs, the original supervisor pin map, the test pads, coverlay around the battery bonds, and body connectivity after simulated cuts at the mark and 0.15 mm to either side. It compares both Hagalu layouts after translating the harvesting bank by the bend-spacing difference. The packaging command writes one ZIP per form under the ignored `flex100/review/` directory. Each contains Gerbers and drill, BOM and CPL, mechanical drawing, placement witnesses and a SHA-256 manifest.

Before releasing 100 of each, obtain JLC’s processed coverlay/paste, orientation overlay, supported panel and assembly-fixture drawing, finished stack tolerance and inventory allocation. Check solar cold start, burst reception and antenna range against the fabricated S6, both flat and folded. Fit and handle a 337 on an Irulu sample, check supply polarity and burst sag, then verify antenna reception after removing the tail. The fabricated S6 and Irulu-001 provide the physical references. [CAM review](manufacturing.md) · [Bench observations](../docs/tags.md)
