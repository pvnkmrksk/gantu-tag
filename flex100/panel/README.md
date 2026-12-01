# Flex batch 1: 72 Hagalu, 108 Irulu and 36 motion Irulu in one order

> **Current build (1 December, SOT-23-3 supervisor revision), supersedes the details below:** four designs on a **109 × 190 mm** panel. JLC adds 5 mm rails (Panel by JLCPCB, 1 × 1), which brings it to 119 × 200 mm. JLC's flex assembly check only accepts rails JLC adds itself.
> Rows per panel: 9 flat Hagalu (`HS`, [hagalu-flat](../hagalu-flat/hagalu_flat.kicad_pro)), 9 fold Hagalu (`HF`, [hagalu-fold](../hagalu-fold/hagalu_fold.kicad_pro)), 27 V1 Irulu (`IR`) and 9 motion Irulu (`IM`). Four assembled panels: 36 + 36 Hagalu, 108 Irulu, 36 motion. Both Hagalu variants now use TI **TPS3839G18DBZR** (`C544505`, SOT-23-3 DBZ, 1.67 V falling, 150 nA typ, 200 ms typ, push-pull active-low) inside the exact unchanged board outlines (+~7.5 mg, 0.00 mm² area change, single reel with 2,609 in stock on 1 Dec, replacing the scarce 1 × 1 mm TPS3831 X2SON-4 reel split and eliminating its 0.51 stencil area-ratio issue).
> Irulu tongue: the cell-side contact is a 0.76 × 3.5 mm band starting 1.05 mm past the rim fold. The root stays insulated next to the negative cap, and the last 2.3 mm of the tip stays insulated, so a trimmed tongue keeps exposed copper. The tag number sits on the outer face between the two folds.
> Labels (silkscreen only): each tag carries its panel position 01–54. Hagalu backs read ಹಗಲು / Gantu-tag / number / pvnkmrksk, with an antenna mark at the ANT land; the fold hides them on `HF`. The frame beside each tag reads its variant and number: `S6`, `S6F` (fold), `V1`, `V1M` (motion). A 9 mm bottom frame holds a repository QR, ಹಗಲು ಇರುಳು and "made by pvnkmrksk / Pavan Kumar Kaushik". Kannada uses the Noto Sans Kannada outline font, which must be installed for a rebuild. [Close-ups](review/labels.png)
> Checks: unit ERC, refilled DRC + schematic parity (0/0/0 on both Hagalu boards), panel DRC (0 violations, 0 unconnected), `check-release.py` (2,556 schematic pin/net matches, 504 placements across 14 BOM lines), and `check-coverlay.py` (0/62 native openings below 0.15 mm on `HF`, 2/58 pre-existing `J1` openings on `HS`) all pass. Tail cuts at the mark ±0.15 mm open nothing on all four boards.
> JLC: Flex, 2 layers, 0.12 mm, **Different Design 4**, Panel by JLCPCB 1 × 1 with 5 mm rails, confirm production file and confirm parts placement on, 4 of 5 panels assembled. Board quote €51.92.
> SHA-256: gerbers `9b7a720c08f7e32d929111ad7f70f7f205f8953a90f9ed8c85926b2c07714097`, BOM `648a085d5166379fb1166728b8676ef9e013f813eeb33ff116c5ff790b80f280`, CPL `f31413f43bfa891a6dec77e28cc10591eafb05dd5a6b3222d8c6ba657a6b1e0f`. The written review below covers the earlier unlabelled ZIP `2e774dde…`.
> On JLC's BOM page, tick any lines it leaves unticked (it flags lines that mix tag families, such as C141660, C1525, C26083, C6062024, C5203638).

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
