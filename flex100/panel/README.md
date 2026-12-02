# Flex batch 1: 108 Hagalu (3 photodiode variants) and 108 Irulu (24 motion + 84 pure V1) in one order

> **Current build (2 December, 4-copper-variant scale-up panel), supersedes the details below:** four copper designs on a **109 × 190 mm** panel (`Different Design = 4`). JLC adds 5 mm rails (Panel by JLCPCB, 1 × 1), bringing it to 119 × 200 mm. JLC's flex assembly check only accepts rails JLC adds itself.
> **Rows per panel (54 tags/panel → 4 assembled panels = 216 tags):**
> - Row 1 (`F2`, units 01–09, **36 tags**): [hagalu-foa2704](../hagalu-foa2704/hagalu_foa2704.kicad_pro) — flat S6 + `FOA2704` (`C56445420`, OLGA-2 `2.0×1.8 mm`, compact `6.62 × 12.77 mm` drop-in) + SOT-23-3 `TPS3839G18DBZR` (`C544505`).
> - Row 2 (`Z3`, units 10–18, **36 tags**): [hagalu-zspd3215](../hagalu-zspd3215/hagalu_zspd3215.kicad_pro) — flat S6 + `ZSPD-Z3215C-10A-Z2` (`C5337521`, 1206, `6.62 × 16.67 mm`, \$0.32/tag diodes) + `TPS3839G18DBZR` (`C544505`).
> - Row 3 (`X3`, units 19–27, **36 tags**): [hagalu-xls3220](../hagalu-xls3220/hagalu_xls3220.kicad_pro) — flat S6 + `XL-S3220PDC` (`C51905234`, `3.2×2.0×0.6 mm`, `7.30 × 14.91 mm`, 6.5k stock) + `TPS3839G18DBZR` (`C544505`).
> - Rows 4–6 (`IM`, units 28–54, **108 tags**): [irulu-ac-motion](../irulu-ac-motion/irulu_ac_motion_flex.kicad_pro) unified flex-tongue copper — **`Ø6.89 mm` (`37.3 mm²`) pure V1 disc + rounded-tip `1.40 mm` positive tongue (`0.76 × 6.08 mm` exposed ENIG strip `s = 4.20–10.28 mm` after the danger zone, covering both `337` and `377` `+` walls & centers plus bonus `ZA10`/`ZA312`/`ZA13`, trimmable anywhere along the strip) + two-cut zero-static-leakage AC-coupled motion pod** (`CUT 1` at `Y = 103.70 mm` leaves the `Ø6.89 mm` pure V1 field tag; `CUT 2` at `Y = 107.38 mm` drops the `J1` tail while keeping the flyable AC-coupled motion pod: `SW1` + `10 MΩ` `R3` / `10 nF` `C3` / `1 MΩ` `R2`, `0.000 µA` open / `0.155 µA` stuck closed, `~5.1 ms` pulse, `−0.14 V` max undershoot). **21/27 pure V1 (`84` tags, units 28–48 / `IM01–IM21`, `SW1/R2/R3/C3` DNP with paste stripped)** and **6/27 AC-motion (`24` tags, units 49–54 / `IM22–IM27`, `SW1/R2/R3/C3` fitted)**. See [hagalu-photodiode-variants.md](../hagalu-photodiode-variants.md).
> **Key BOM totals (4 assembled panels, 16 BOM lines, 564 placements/panel):** `IN100` (`C6062024`) ×216, `26 MHz` (`C5203638`) ×216, `100 µF` (`C141660`) ×216, `TPS3839G18DBZR` (`C544505`) ×108, `FOA2704` (`C56445420`) ×216, `ZSPD-Z3215C` (`C5337521`) ×216, `XL-S3220PDC` (`C51905234`) ×216, Irulu `0201` disc passives `100 nF` (`C5142565`) ×216 and shared `1 MΩ` (`C295786`) ×132 (`108` `R1` + `24` `R2`), AC-motion pod parts (`IM22–IM27` only) `HX-0805-C2` (`C42371121`) ×24, `10 nF 0201` (`C272853`) ×24, `10 MΩ 0201` (`C469663`) ×24.
> **Labels (silkscreen only):** each tag carries its panel position `01–54`. Hagalu backs read ಹಗಲು / Gantu-tag / number / pvnkmrksk with an antenna mark at `AE1`; front disposable tails read `S6 F27`, `S6 Z32`, `S6 X32`. Irulu units carry `CUT1` and `CUT2` silkscreen marks on the two cut waists. Frame labels read `F27 01–09`, `Z32 10–18`, `X32 19–27`, `V1 28–54` (`49–54` = AC-motion fitted, recorded in `units.csv`). A 9 mm bottom frame holds a repository QR, ಹಗಲು ಇರುಳು and "made by pvnkmrksk / Pavan Kumar Kaushik". Kannada uses the Noto Sans Kannada outline font.
> **Checks:** `irulu-ac-motion` passes ERC/DRC/parity (`0/0/0`), retains `0` disconnected nets across ±0.15 mm on both `CUT 1` (`103.55–103.85 mm`) and `CUT 2` (`107.23–107.53 mm`) with zero front-over-back track overlap across both necks (`F.Cu` `99.32/99.86/100.40` staggered `0.27 mm` vs `B.Cu` `99.59/100.13/100.67`, `0.42–0.44 mm` lateral gaps) and bold `0.15 mm` cut bars on both sides; panel DRC 0 violations / 0 unconnected; `check-release.py` passes (13 Gerber/drill members match fresh export, 2,781 schematic pin/net matches across 54 units, 564 top placements agree with BOM & CPL); `check-coverlay.py` passes with **`0/53` native openings below `0.15 mm` on `IM`** (`min 0.1652 mm` native / `+0.0651 mm` at `+0.10 mm` expansion) and `F2`/`Z3`/`X3` min `0.1300 mm` native / `+0.0300 mm` at `+0.10 mm`; `F_Paste` verified 0 DNP paste pads on `IM01–IM21` and 48/48 fitted paste pads on `IM22–IM27`.
> **JLC upload & placement preview:** Flex, 2 layers, 0.12 mm, **Different Design 4** (or `1` if JLC's "Optimize Panel for Flex PCBA" modal locks it after setting Panel by JLCPCB 1 × 1 with 5 mm rails), confirm production file and confirm parts placement on, 4 of 5 panels assembled. **CPL rotation offsets (`cpl_rotation_offsets` in `panel.json`):** `C544505` (`TPS3839G18DBZR`) `+180°` and `C51905234` (`XL-S3220PDC`) `+180°` are baked into `CPL.csv` and visually verified aligned in JLC's live 2D placement preview (`C5337521` `ZSPD-Z3215C`, `U1`, `Y1`, `D2`, `SW1` verified aligned at `0°` offset; `C56445420` `FOA2704` footprint is built by JLC post-payment and covered by `Confirm Parts Placement = Yes`).
> **SHA-256:** gerbers `1ccc3dca4af534554ecd15d789efefecfe424e14b8210594ba5ad5d9399c7e3b`, BOM `01d587cc9192c6f3839dee0f2d7cfbdfee6c9fe859d285af7c658075e1cf508e`, CPL `ad0c7aa1bc3ff4888ae3e33ee82c165e9524ccce1ebc8cda509a06e27964e471`. The written review below covers the earlier unlabelled ZIP `2e774dde…`.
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
