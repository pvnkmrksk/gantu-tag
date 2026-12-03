# Flex batch 1: 120 Hagalu (3 photodiode variants) and 120 Irulu (24 motion + 96 pure V1) with cuttable 30.5 mm flex monopoles

> **Current build (3 December, 60-up symmetric 240 × 134 mm JLC flex-carrier monopole panel), supersedes the details below:** four copper designs laid out symmetrically on a **230 × 124 mm** panel (`15 cols × 4 rows = 60 tags/panel`, `Different Design = 4`). JLC adds 5 mm rails on all four sides (`Panel by JLCPCB, 1 × 1`), bringing it to **240.0 × 134.0 mm** — matching JLCPCB's exact **`240 mm`** flex assembly carrier width, well below JLC's `250 × 250 mm` flex PCBA envelope, with `≥ 2.35 mm` laser-routing clearance everywhere (exceeding JLC's `2.0 mm` FPC unit-spacing guideline). Every unit has **4-point panel retention** for paste printing, 0.4 mm QFN placement, reflow airflow, and handling: **two `1.0 mm` backbone tabs** (`4.10 mm` apart, `3.10 mm` laser slot) on every Hagalu body top and Irulu J1 end, a **`0.8 mm` laser-cut snip-tab** anchoring every `30.5 mm` antenna tip to the opposite backbone, a **`1.0 mm` vertical snip-tab** linking each pair of facing Hagalu `J1` tails end-to-end, and a **`0.8 mm` snip-tab** linking each pair of facing Irulu `+` battery tongues tip-to-tip. All four designs drop the unused `AE2` dipole pad, maximize continuous two-layer monopole counterpoise GND pours + perimeter stitching vias, and add a **cuttable `30.5 mm` single-layer `F.Cu` flex-PCB monopole (`0.30 mm` trace inside a `0.94 mm` strip, `1 mm` trim ticks from `22–30 mm` with bolder `25`/`30 mm` index marks)** with an inline top-side `AE1` (`0.80 × 1.00 mm`) solder/epoxy fallback pad and a `CUT ANT` bar right past `AE1` (zero GND copper crossed, `< 0.35 mm` stub if snipped for nitinol wire). Built via [add-flex-antenna.py](../add-flex-antenna.py) and [build-panel.py](build-panel.py).
> **Bands per panel (60 tags/panel → 4 assembled panels = 240 tags, exact `1:1` Hagalu:Irulu and `1:1:1` photodiode split):**
> - Band 1 (`Hagalu`, units `01–30`, **3 equal 5-column self-paired symmetric blocks**, `≥ 2.35 mm` laser clearance): cols `1–5` **`5 × F2 (0°) ↔ 5 × F2 (180°)`** = **`10 F2` (`40` @ 4 panels)** [hagalu-foa2704](../hagalu-foa2704/hagalu_foa2704.kicad_pro) (`FOA2704`, `C56445420`, retained `6.62 × 13.26 mm` + `30.5 mm` aft flex antenna); cols `6–10` **`5 × Z3 (0°) ↔ 5 × Z3 (180°)`** = **`10 Z3` (`40` @ 4 panels)** [hagalu-zspd3215](../hagalu-zspd3215/hagalu_zspd3215.kicad_pro) (`ZSPD-Z3215C-10A-Z2`, `C5337521`, retained `6.62 × 17.16 mm` + `30.5 mm` aft flex antenna); cols `11–15` **`5 × X3 (0°) ↔ 5 × X3 (180°)`** = **`10 X3` (`40` @ 4 panels)** [hagalu-xls3220](../hagalu-xls3220/hagalu_xls3220.kicad_pro) (`XL-S3220PDC`, `C51905234`, retained `7.30 × 15.40 mm` + `30.5 mm` aft flex antenna). All three share the compacted `4.94 mm` off-center `J1` head (staggered zero-overlap `CUT` at `Y = 103.50 mm`), `TPS3839G18DBZR` (`C544505`), and unbroken `B.Cu` + `F.Cu` monopole counterpoise.
> - Band 2 (`Irulu`, units `31–60`, **15 identical self-paired symmetric columns**, `≥ 2.93 mm` laser clearance, **`30 IM/panel` = `120` @ 4 panels**): [irulu-ac-motion](../irulu-ac-motion/irulu_ac_motion_flex.kicad_pro) — **`Ø6.89 mm` pure V1 disc + untouched `1.40 mm` rounded-tip positive battery fold tongue (`B.Cu` `0.76 × 6.08 mm` exposed ENIG strip for `337`/`377`/`ZA10`/`ZA312`/`ZA13`) + fold-side (`-Y`) zero-via `F.Cu` cuttable `30.5 mm` flex monopole (`1.78 mm` slot clear of the positive tongue, `AE1` fallback pad completely outside the `Ø6.8 mm` `377` can on `F.Cu`) + compacted `5.10 × 2.95 mm` (`15.0 mm²`, `-29%` area vs. `6.60 × 3.20 mm`) two-cut zero-static-leakage AC-motion pod** (`CUT 1` `Y = 103.68 mm`, `CUT 2` `Y = 107.03 mm`). **24/30 pure V1 (`96` tags @ 4 panels, units `31–54` / `IM01–IM24`, labeled `V1`, `SW1/R2/R3/C3` DNP with paste stripped)** and **6/30 AC-motion (`24` tags @ 4 panels, units `55–60` / `IM25–IM30`, labeled `IM`, fitted)**.
> **Key BOM totals (4 assembled panels = 240 tags, 16 BOM lines, 624 placements/panel):** `IN100` (`C6062024`) ×240, `26 MHz` (`C5203638`) ×240, `100 µF` (`C141660`) ×240, `TPS3839G18DBZR` (`C544505`) ×120, `FOA2704` (`C56445420`) ×240, `ZSPD-Z3215C` (`C5337521`) ×240, `XL-S3220PDC` (`C51905234`) ×240, Irulu `0201` disc passives `100 nF` (`C5142565`) ×240 and shared `1 MΩ` (`C295786`) ×144 (`120` `R1` + `24` `R2`), AC-motion pod parts (`IM25–IM30` only) `HX-0805-C2` (`C42371121`) ×24, `10 nF 0201` (`C272853`) ×24, `10 MΩ 0201` (`C469663`) ×24.
> **Checks:** all 4 unit boards pass ERC/DRC/unconnected (`0/0/0`); Irulu min via hole-wall spacing `0.474 mm` and min copper-to-edge `0.310 mm`; zero front-over-back track overlap across Hagalu `CUT` (`Y = 103.50 mm`), Irulu `CUT 1` (`103.68 mm`) and `CUT 2` (`107.03 mm`), and zero GND copper across `CUT ANT` on all 4 designs; panel DRC `0` violations / `0` unconnected; `check-release.py` passes (13 Gerber/drill members match fresh export, `3,030` schematic pin/net matches across `60` units, `624` top placements agree with BOM & CPL including `180°` rotated partner rows); `check-coverlay.py --panel` passes with **`0/52` native openings below `0.15 mm` on `IM`** (`min 0.1650 mm` native / `+0.0650 mm` at `+0.10 mm`) and `F2`/`Z3`/`X3` `1/57` native (`min 0.1373 mm` native / `+0.0372 mm` at `+0.10 mm`).
> **JLC upload & placement preview:** Flex, 2 layers, 0.12 mm, **Different Design 4** (or `1` if JLC's "Optimize Panel for Flex PCBA" modal locks it after setting Panel by JLCPCB 1 × 1 with 5 mm rails), confirm production file and confirm parts placement on, 4 of 5 panels assembled. Confirm with JLC whether `FOA2704` (`C56445420`, ×240) is machine-placed or hand-soldered. **CPL rotation offsets (`cpl_rotation_offsets` in `panel.json`):** `C544505` (`TPS3839G18DBZR`) `+180°` and `C51905234` (`XL-S3220PDC`) `+180°` are baked into `CPL.csv` (with `180°` rotated rows automatically accounted for).
> **SHA-256:** order bundle `65b5d452ead17a071a9ea40d2470244454f6317dbf11d0cf9c7854d1ba2a9b51`, gerbers `cb072b96bcd7262a5e9bd41fc3a577f429af187da8d9e0f524d8ceceadc14a2f`, BOM `da7459cdb486e1d26bb6875ec25b646b0b3da309c5c552da8179f78de302af73`, CPL `e27e8e5112f7bb3b77eba39687fbe7057ee52a818e743c2e2d33f6a6b4575676`. The written review below covers the earlier unlabelled ZIP `2e774dde…`.
> On JLC's BOM page, tick any lines it leaves unticked (it flags lines that mix tag families, such as C141660, C1525, C295786, C5142565, C6062024, C5203638).

## Verify the current release

The [independent Batch 1 review](review/batch1-review.md) records the findings for this ZIP, including the coverlay, stencil and trim marks. From the repository root, run the following with the KiCad version recorded in the Gerber job (10.0.7 for this release).

```sh
python3 flex100/panel/check-release.py
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 flex100/check-coverlay.py --panel --plot flex100/panel/review/batch1-coverlay.svg
```

The first command compares the actual ZIP with a fresh export, runs panel DRC, matches the four schematics to Gerber pad nets and checks the BOM and CPL. It uses a temporary directory. The second measures openings on one panelized unit of each design and writes the per-pad results under the ignored `flex100/review/batch1/` folder. Approve the vendor's processed coverlay, stencil, fixture and placements separately.

## Earlier three-design panel

The quantities, carrier description, prices, hashes and upload settings in the following historical sections refer to the earlier panel. Use the four-design settings and release hashes at the top for this order.

![Component side of one 119 × 200 mm panel, rendered with yellow coverlay](review/panel_3d_top.png)

One flex order carries three designs on a 119 × 200 mm panel. Each panel is an even grid of 9 columns and 6 rows, 54 tags. The top two rows are Hagalu and the other four are Irulu. The last two places in the bottom row are the motion variant. Order 5 panels and assemble 4, for **216 tags**. Upload `fab/gantu_flex_batch1/` as a single flex PCB order with top-side assembly, and set **Different Design = 3**.

| Design | Copper | Per panel | 4 assembled panels |
|---|---|---:|---:|
| **Hagalu** (`HO`) | [Fabricated S6 circuit in two bays](../hagalu-fold/hagalu_fold.kicad_pro). Fold it at assembly, or leave it flat at 6.40 × 16.06 mm. | 18 | **72** |
| **Irulu** (`IR`) | [Fabricated V1 circuit](../irulu-v1/irulu_v1_flex.kicad_pro) with the cell-wall positive tongue. No motion parts or pads. | 34 | **136** |
| **Irulu motion** (`IM`) | [V1 radio plus SW1, R2, R3 and C3 to GPIO2](../irulu-motion/irulu_motion_flex.kicad_pro), all fitted | 2 | **8** |

## Why one order

JLC accepts and prices this as one order.

- **Designs allowed:** the flex quote form offers *Different Design* 1–4 with *Panel by Customer*.
- **No audit charge:** JLC's extra-charge table treats a panel with three or fewer different designs and three or fewer stiffeners as **one design, with no extra cost**. [FPC extra charges](https://jlcpcb.com/help/article/fpc-extra-charges)
- **Price:** on 30 November the quote form gave, for 5 panels at 2 layers, 0.12 mm, ENIG and standard 4–5 day build:

| Board fabrication | Price |
|---|---:|
| This panel, 119 × 200 mm, 2 designs | **$45.76** (the second design adds $4.96) |
| Two single-design panels (113 × 142 and 178 × 135 mm) | $35.50 + $41.00 = $76.50, before a second assembly setup |

The third design is priced on the quote form at upload.

The same page also says "maximum 10 PCBs are allowed in the panel" when designs are mixed. That reads as a limit on designs, but JLC's file review is the final word. If it objects, single-design layouts can be rebuilt from `panel.json`.

**Assembly carrier.** JLC's flex assembly needs one panel side to be exactly 79, 119 or 240 mm, the other side at least 70 mm, and 5 mm rails on all four sides. This panel measures **119.0 × 200.0 mm** with 5 mm rails.

## Layout

| | |
|---|---|
| Grid | 9 columns at one 11.99 mm pitch. Hagalu rows are 25.32 mm tall and Irulu rows 23.55 mm. |
| Between tags in a row | 3.94 mm for Hagalu, 4.6–4.7 mm for Irulu |
| Between rows | 2.5 mm, a 3.0 mm backbone, then 2.5 mm |
| Rails | 5 mm all round. Corner 2 mm tooling holes. Three 1 mm fiducials on the side rails, one offset. |
| Tabs | 1.0 mm laser-cut: top and bottom of every tag, and the sides of the heads and Irulu discs |
| Local fiducials | 1 mm, on the backbone above each tag |
| Holes | 834 per panel. The smallest via drill is 0.15 mm, on the motion units, so there is no small-via fee. |

The panel passes KiCad DRC with no violations or unconnected items, under JLC's flex rules: 0.30 mm copper to a laser-cut edge and 0.10 mm clearance. All three unit boards pass DRC and ERC and match their schematics. Both Irulu boards keep every retained connection when cut at the mark or 0.15 mm either side. The V1 cut line is at Y 104.05 mm in the middle of its 2.0 mm neck.

| After trimming | Flat | Formed |
|---|---|---|
| Hagalu | 6.40 × 16.06 mm | 6.40 × 8.36 mm folded |
| Irulu | 7.30 × 14.65 mm, tongue unfolded | 7.30 × 7.70 mm, tongue down the cell wall |
| Irulu motion | 7.26 × 15.56 mm | 7.26 × 8.59 mm |

## The Irulu positive tongue

A 1.40 × 7.00 mm flex tongue leaves the rim at 12 o'clock. It carries VCC on its cell-facing side from the via under C1. A single exposed 0.76 × 5.40 mm strip on that side contacts the can wherever it touches. The tongue does not wrap round the cell: it runs down the side wall, and a band round the cell holds it there. The can wall is positive on all of these cells:

| Cell | Size | Positive contact |
|---|---|---|
| 337 / SR416 silver oxide | Ø4.8 × 1.65 mm | Wall. Or fold the tip under the flat + face. |
| Zinc-air 10 | Ø5.8 × 3.6 mm | Wall only |
| Zinc-air 312 | Ø7.9 × 3.6 mm | Wall only. The cell overhangs the disc by 0.3 mm. |
| Zinc-air 13 | Ø7.9 × 5.4 mm | Wall only, using nearly the whole strip |

Keep tape, epoxy and UV glue off the air holes in a zinc-air cell's flat + face. Starting a tag and holding the radio burst on zinc-air are both untested.

**Fit a cell:**

1. Program and test each tag, then cut the tail.
2. **Negative:** put silver epoxy or a disc of z-axis conductive tape on the rear Ø2.0 mm contact through the washer. Seat the cell cap down.
3. **Positive:** bend the tongue down at the rim, with silver epoxy or conductive tape on the strip.
4. Hold the stack with small rubber bands while the epoxy cures.
5. Tack it with UV glue away from both contacts, cure it, then remove the bands.
6. If a tongue cracks, cut it short and wire the remaining strip to the can.

## Parts

Checked against JLC public stock on 30 November 2026 at 20:26 UTC, with JLC's listed loss. Every line is covered.

| Part | Order | Stock |
|---|---:|---:|
| IN100, C6062024 | 216 | 622 |
| 26 MHz crystal, C5203638 | 216 | 1,239 |
| 100 µF 0805, C141660 | 216 | 104,826 |
| TEMD7000 photodiode, C145328 | 432 | 4,286 |
| TPS3831G18DQNR, C2066667: HO01–HO07 | 28 | 32 |
| TPS3831G18DQNT, C2871539: HO08–HO18 | 44 | 50 |
| Motion switch and three 0201s | 8 each | 15,130 or more |

The two supervisor lines are the tight ones; C2066667 fell from 42 to 32 during the day. Recheck them in the cart. If one drops, change `per_panel` in `panel.json` and rebuild.

## Upload

| File | Where | SHA-256 |
|---|---|---|
| `gantu_flex_batch1_gerbers.zip` | Flex PCB order | `2bc54fae3c2f74778f4c0a5efb5cd8449810b57985acca22f0ff1b06341f4359` |
| `BOM.csv` | Assembly → BOM | `b4c27b89df8ddcc03dc408a7e0b019092773581a3fbd1c288cf66d670726b73a` |
| `CPL.csv` | Assembly → CPL | `b06ca80c1f0a44ba5d3b57049aa9146d24581d9fe24a3b2519078672f805a916` |

Order settings:

- Flex, 25 µm dielectric, 2 layers, 119 × 200 mm, quantity 5.
- Different Design 3, Panel by Customer, 0.12 mm, yellow coverlay, white legend, ENIG.
- Assembly: top side, 4 panels.
- In the placement preview, check:
  - U1 pin 1 by the crystal, and crystal pins 1/3.
  - Hagalu U2 pin 1, the D2 cathode and the photodiode cathodes.
  - SW1 on IM01 and IM02.

`units.csv` lists every tag's position and design. References carry the tag, for example `U1_IR07`.

## Before paying

- Read JLC's file review, and ask for the processed coverlay and paste plots around the IN100, U2, Y1 and the Irulu rear contacts.
- The Hagalu crease and the Irulu tongue bend are one-time forms. Neither has been tried on this laminate yet.
- Not in this order: a Hagalu light-to-ADC variant, the compact flat Hagalu and the compact Irulu study.

## Rebuild

From this folder, with KiCad 10:

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 build-panel.py panel.json
```

The script copies the three unit boards into the grid and draws the rails, backbones, tabs and fiducials. It assigns the U2 split, refills the pours under the flex rules, and writes the Gerber zip, BOM, CPL and unit map. The [review renders](review/) are made with `kicad-cli pcb render --use-board-stackup-colors`.
