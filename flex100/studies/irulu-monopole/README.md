# Compact Irulu with one antenna wire

![Routed motion board and compact component placement shown at the same scale](../../irulu/monopole-placement.svg)

The [editable KiCad project](irulu_337_flex.kicad_pro) puts C3, R2 and R3 together between R1 and the motion switch SW1. The two resistors share the former antenna area. All ten SMT components fit on the front. The IN100 and C4 retain their fabricated positions. The four programming holes and two exposed debug dots stay on the removable head, attached by a 1.80 mm neck.

| After trimming | Width | Height |
|---|---:|---:|
| Fabricated Irulu V1 | 7.20 mm | 7.65 mm |
| Routed lower-switch version | 7.26 mm | 8.59 mm |
| Previous compact study | 7.75 mm | 7.61 mm |
| Revised compact layout | 7.58 mm | 7.26 mm |

**Component placement.** Relative to the previous compact study, Y1 moved down 0.69 mm. C1 and C2 moved left about 0.40 mm each, R1 by 1.52 mm and C3 by 1.51 mm. SW1 moved 0.38 mm left and 0.23 mm up, with its long axis turned across the shoulder. R2 and R3 have 0.182 mm between their nearest copper lands and 0.032 mm between their placement courtyards. Their assembly needs a shared flex coverlay opening with individual stencil apertures. Ask JLC to review the processed coverlay and paste plots around these parts. [JLC flex coverlay rules](https://jlcpcb.com/capabilities/flex-pcb-capabilities/)

**Antenna and ground.** Fit one approximately 31 mm length of 0.10 mm enamelled wire to AE1. A straight 1.54 mm trace on the front takes the RF signal to this Ø0.45 mm wire pad. The exposed ground pad below Y1 is now Ø0.65 mm. It has approximately 0.32 mm copper-to-outline clearance and 0.52 mm between its expanded coverlay opening and the nearest other opening. Leave G bare for the single-wire assembly. [InPlay RF layout guidance](https://www.inplay-tech.com/IN100_datasheet.pdf#page=40)

**Battery positive.** The separate 0.80 × 0.50 mm oval is connected by a covered front trace to the original VCC via and the C1 supply net. Its opening has 0.565 mm of coverlay to the nearest component opening. The marked Ø0.25 mm wire contact at board coordinates (102.405, 97.042) clears SW1 by 0.890 mm and C1 by 1.228 mm. Pre-tin the insulated lead and tack it at the marked point before fitting the cell. The bore has 0.176 mm nominal clearance to the expanded opening. Ask CAM to preserve the covered bore. Inspect the wire joint on a sample and use the original underside negative bond and insulating washer. [Rear washer and cell mounting](../../irulu/README.md#battery-and-antenna-assembly)

**Electrical checks.** KiCad reports zero schematic errors, layout violations, open connections or schematic-to-board mismatches. All retained pads remain connected with the head cut at board Y = 103.50, 103.65 or 103.80 mm. Rear ground connected to the cell backs the full width of the external antenna feed and the entire wire pad. The two crystal traces are on the front and have no vias.

**Coverlay check.** Three of the 53 drawn openings fall below JLC’s 0.15 mm opening-to-foreign-trace clearance. Expanding every opening by at least 0.10 mm per edge gives 19 of 53 below target. U1 pad 3 is the closest, with 0.108 mm as drawn and 0.008 mm after expansion. C1 now clears the R2 ground trace by 0.163 mm with expansion. Review the processed openings with JLC before releasing this compact revision. [Clearance plot](coverlay.svg) · [JLC flex spacing](https://jlcpcb.com/capabilities/flex-pcb-capabilities/)

**Qualification.** The rear battery negative uses a Ø2.00 mm opening over Ø2.60 mm copper. The drawn opening clears the covered VCC trace by 0.410 mm. Ask JLC to preserve this opening size on the processed artwork and quote its two-layer flex service for Ø0.10 mm drilled vias on Ø0.30 mm lands. Compare startup and reception with the fabricated V1 after fitting the cell and single antenna wire. Verify the 26 MHz crystal frequency on a sample and check the motion count after removing the head. The lower-switch board remains the [100-piece pre-CAM reference](../../manufacturing.md). [InPlay crystal oscillator](https://www.inplay-tech.com/IN100_datasheet.pdf#page=30) · [JLC flex capabilities](https://jlcpcb.com/capabilities/flex-pcb-capabilities/)

Run these checks from the repository root using KiCad’s Python. The first command measures the full RF trace and wire pad against connected battery ground and regenerates the drawing. The second checks the retained pads with both copper faces clipped 0.15 mm above and below the cut mark and at the mark itself.

```sh
python3 flex100/irulu/draw-monopole-study.py
python3 flex100/irulu/check-retained.py
python3 flex100/check-coverlay.py --forms irulu --irulu flex100/studies/irulu-monopole/irulu_337_flex.kicad_pcb --output /tmp/irulu-compact-coverlay --plot flex100/studies/irulu-monopole/coverlay.svg
```
