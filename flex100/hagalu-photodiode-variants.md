# Hagalu S6 Photodiode Variants (`FOA2704`, `ZSPD-Z3215C`, `XL-S3220PDC`)

Three self-contained KiCad 10 flex variants cloned from [hagalu-flat](hagalu-flat/hagalu_flat.kicad_pro) (which includes the SOT-23-3 `TPS3839G18DBZR` supervisor `C544505`). Every radio, power, timing, RF-launch, and programming-tail component and trace below `Y = 94.80 mm` is **100% bit-for-bit identical** to `hagalu-flat` — only `PD1–PD6`, their collector pads/tracks, and the collector outline (where required) change.

## Side-by-side summary

| Variant | Folder | Photodiode (LCSC) | Package (mm) | Array | Retained body (mm) | Area Δ vs S6 | Est. mass Δ | 6× Cost (@100–200) | JLC stock (2 Dec) |
|---|---|---|---|---|---|---:|---:|---:|---:|
| **Baseline** | [hagalu-flat](hagalu-flat/hagalu_flat.kicad_pro) | `TEMD7000X01` (`C145328`) | 0805 (`2.0×1.25×0.85`) | 2×3 | `6.62 × 12.77` (`84.1 mm²`) | `0.0 mm²` | `+0 mg` | \$2.46 | 4,278 |
| **V1** | [hagalu-foa2704](hagalu-foa2704/hagalu_foa2704.kicad_pro) | `FOA2704` (`C56445420`) | OLGA-2 (`2.0×1.8×0.70`) | 3×2 | `6.62 × 12.77` (`84.1 mm²`) | **`0.0 mm²`** | **`+2 mg`** | **\$1.78** (−28%) | 996 |
| **V2** | [hagalu-zspd3215](hagalu-zspd3215/hagalu_zspd3215.kicad_pro) | `ZSPD-Z3215C-10A-Z2` (`C5337521`) | 1206 (`3.2×1.5×1.10`) | 3×2 | `6.62 × 16.67` (`109.9 mm²`) | `+25.8 mm²` | `+36 mg` | **\$0.32** (−87%) | 1,780 |
| **V3** | [hagalu-xls3220](hagalu-xls3220/hagalu_xls3220.kicad_pro) | `XL-S3220PDC` (`C51905234`) | 3220 (`3.2×2.0×0.60`) | 2×3 | `7.30 × 14.91` (`103.2 mm²`) | `+19.1 mm²` | `+22 mg` | **\$2.06** (−16%) | 6,543 |

> Mass deltas include both the 6 photodiodes and the extra `0.12 mm` 2-layer flex substrate (`~0.22 mg/mm²`).

## Visual review (top renders)

- V1 (`S6 F27`): [hagalu_foa2704_3d_top.png](hagalu-foa2704/hagalu_foa2704_3d_top.png)
- V2 (`S6 Z32`): [hagalu_zspd3215_3d_top.png](hagalu-zspd3215/hagalu_zspd3215_3d_top.png)
- V3 (`S6 X32`): [hagalu_xls3220_3d_top.png](hagalu-xls3220/hagalu_xls3220_3d_top.png)

## KiCad & manufacturing stress-test results

All checks run with KiCad 10 (`kicad-cli` + `pcbnew` Python), [check-coverlay.py](check-coverlay.py), and [check-retained.py](irulu/check-retained.py):

| Check | Baseline (`hagalu-flat`) | V1 (`hagalu-foa2704`) | V2 (`hagalu-zspd3215`) | V3 (`hagalu-xls3220`) |
|---|---|---|---|---|
| Schematic ERC errors | 0 | **0** | **0** | **0** |
| PCB DRC violations / unconnected / parity | 0 / 0 / 0 | **0 / 0 / 0** | **0 / 0 / 0** | **0 / 0 / 0** |
| Radio-bay invariance (`Y ≥ 94.80 mm`) | Reference | **100% exact** | **100% exact** | **100% exact** |
| 6-diode series polarity (`K=1 → A=2`, `GND → VCC`) | PASS | **PASS** | **PASS** | **PASS** |
| Tail-cut retained nets (`102.40 / 102.55 / 102.70 mm`) | 0 open | **0 open** | **0 open** | **0 open** |
| PD stencil area ratio (`0.10 mm` foil, JLC min `≥0.66`) | 2.87 | **1.84** | **2.94** | **2.13** |
| Bottom paste apertures | 0 | **0** | **0** | **0** |
| PD coverlay native min (`<0.15 mm` count) | `0.150 mm` (0/12) | **`0.250 mm` (0/12)** | **`0.300 mm` (0/12)** | **`0.300 mm` (0/12)** |
| PD coverlay `+0.10 mm` JLC expansion (`<0.15 mm`) | `0.050 mm` (11/12) | **`0.150 mm` (0/12)** | **`0.200 mm` (0/12)** | **`0.200 mm` (0/12)** |
| Standalone Gerber + POS export | 14 top SMT | **14 top SMT** | **14 top SMT** | **14 top SMT** |

All three variants improve on the baseline collector coverlay clearance, keeping **0/12** tight openings even after JLC's worst-case `+0.10 mm` per-edge coverlay expansion.

## Optical, thermal, and partial-shading stress model

Modeled against `TPS3839G18DBZR` (`V_IT+ = 1.687 V`, `I_q = 150 nA` typ / `500 nA` max), `C1 ≈ 55 µF` effective at 1.7 V DC bias, `~10 µC` per BLE advertising event, silicon temperature coefficient `−2.0 mV/°C` per junction (`−12 mV/°C` across 6 in series), and worst-case 1-of-6 full shading (`5 × 0.55 V = 2.75 V` reverse bias on the shaded diode):

| Variant | Active die (each) | $I_{\text{sc}}$ @ `1 mW/cm²` (940 nm) | $I_D$ @ 25 °C | Modeled $V_{\text{oc}}$ @ `1 mW/cm²` (25 °C / 60 °C) | Cold start @ `1 mW/cm²` | Burst recharge @ `1 mW/cm²` | Reverse shading margin ($V_{R,\max} / 2.75\text{ V}$) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline `TEMD7000` | `0.23 mm²` | `3.0 µA` | 1 nA typ | `2.10 V / 1.68 V` | `32.6 s` | `3.51 s` | `60 V` (21.8×) |
| **V1 `FOA2704`** | `1.51 mm²` | `10.8 µA` | 0.15 nA typ | `1.94 V / 1.52 V` | **`8.7 s`** | **`0.94 s`** | `6 V` (2.2×) |
| **V2 `ZSPD-Z3215C`** | `~1.0 mm²` | `6.5 µA` | ≤10 nA max | **`2.15 V / 1.73 V`** | `14.6 s` | `1.57 s` | `32 V` (11.6×) |
| **V3 `XL-S3220PDC`** | `2.90 mm²` | `≥11.0 µA` | ≤20 nA max | `2.04 V / 1.62 V` (est.) | **`8.6 s`** | **`0.92 s`** | `5 V` (1.8×) |

### Key stress-test takeaways & bench checks
1. **V1 (`FOA2704`) low-light / high-temp $V_{\text{oc}}$ check:** Its datasheet specifies `250 mV` at `0.1 mW/cm²` (535 nm), giving slightly less per-cell voltage headroom at elevated temperature (`60 °C`) in dim shade than `TEMD7000` or `ZSPD-Z3215C`. In outdoor light (`≥5 mW/cm²`) it has ample headroom and charges ~3.7× faster in the exact S6 outline.
2. **V2 (`ZSPD-Z3215C`) best voltage headroom & lowest cost:** Its published `0.41 V` $V_{\text{oc}}$ (`5 mW/cm²`) and `32 V` reverse rating give the strongest voltage and shading margin in the model at \$0.32/tag, trading only `+3.9 mm` length and `+~36 mg`.
3. **V3 (`XL-S3220PDC`) unverified $V_{\text{oc}}$ & `5 V` $V_R$ ceiling:** Largest radiant area (`2.9 mm²`) and deep stock, but XINGLIGHT does not publish $V_{\text{oc}}$; bench-measure low-light $V_{\text{oc}}$ on a sample before scaling. Its `5 V` $V_R$ abs max still has `1.8×` margin under 1-of-6 single-diode shading (`2.75 V`).
4. **JLCPCB placement-preview polarity check (mandatory):** All three footprints place **Pad 1 = Cathode (`K`) on `-X`** (marked with a white dot + bar on `F.SilkS`) and **Pad 2 = Anode (`A`) on `+X`**:
   - `FOA2704`: datasheet p. 3/11 puts Cathode on `-X` (tape pocket left).
   - `ZSPD-Z3215C` (p. 3/6) and `XL-S3220PDC` (p. 7/8): datasheet pin `② = Cathode` (`Mask` / `T`-mark) and `① = Anode`, with Cathode oriented toward the carrier tape sprocket holes. Always confirm the cathode marking aligns with the `F.SilkS` bar/dot in JLC's 3D placement preview before approving SMT assembly.
