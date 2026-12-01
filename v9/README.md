# v9 KiCad projects

Open the `.kicad_pro` in KiCad 10. Each project has a schematic, a PCB with a removable programming tail, and local symbol, footprint and 3D model files. The tails use Ø0.95 mm surface pads on 1.80 mm pitch. The [v8.3 bench checklist](../docs/roadmap.md#stage-0-bench-work-on-the-v83-boards-now) controls the remaining PCB decisions. The v9 project files are their own source. The v8 generators still target the pilot boards.

| Project | Saved PCB draft | Before fabrication |
|---|---|---|
| [Hagalu S6 flex](hagalu/hagalu_v9_s6.kicad_pro) · [render](renders/hagalu-s6.png) | Contoured 6.55 × 11.96 mm body, 6.16 mm-wide harvesting section, and nominal 0.11 mm polyimide stackup. The 8 mm-wide tail carries the four programming pads. | Qualify the ½ oz copper stackup, radio and crystal stiffener, and supported pogo contacts. Check handling at the short neck and confirm coverlay at the photodiode bank. Check RF performance with the glued 0.10 mm wire after removing the tail. |
| [Hagalu square fold](hagalu-fold-square/hagalu_v9_fold_square.kicad_pro) · [render](renders/hagalu-fold-square.png) | Approximately 7.24 × 7.23 mm folded. The constant-width strip carries a 2 × 3 diode bank. | Confirm the flex thickness, coverlay, bend radius, assembly access and RF performance in the folded form. |
| [Hagalu rectangular fold](hagalu-fold-rect/hagalu_v9_fold_rect.kicad_pro) · [render](renders/hagalu-fold-rect.png) | Approximately 4.82 × 12.49 mm folded. Six harvesting diodes share a single row along the constant-width strip. | Confirm the flex thickness, coverlay, bend radius, assembly access and RF performance in the folded form. |
| [Irulu 337](irulu-337/irulu_v9_337.kicad_pro) · [render](renders/irulu-337.png) | Ø6.57 mm circular body for a 4.8 mm 337 (SR416). The centered `-` land is the only underside opening. `+` and the antenna land (`A`) are on the component side, and the programming tail is 8 mm wide. The v8.3 V1 enable is the reference at 0 dBm on one network. | Measure CHIP_EN current and qualify the silver epoxy and washer assembly. Test RF with the 337 installed and the tail removed. The saved PCB uses the default 1.6 mm thickness as a placeholder. Confirm the rigid board thickness and panel with the fab. |
| [Irulu larger cell](irulu-large-cell/irulu_v9_large_cell.kicad_pro) · [render](renders/irulu-larger-cell.png) | Ø10.00 mm circular body on a 0.6 mm rigid draft. The negative contact is underneath and the positive strap pad is on top. | Choose the exact 7.9–9.5 mm cell, insulate the positive pad from the can, and verify contact support and startup. Qualify the +4 dBm, three-network profile on the bench. |

## Hagalu S6 harvest circuit

The six harvesting diodes use Vishay's TEMD7000X01 land pattern, with 1.00 × 1.45 mm pads and a 0.60 mm gap. C1 retains 100 µF. C1 and D2 share the row immediately below the harvesting array. [Vishay TEMD7000X01 datasheet, page 4](https://www.vishay.com/docs/81951/temd7000.pdf#page=4)

The separate photodiode sensor is deferred to a future variant. The compact S6 schematic marks U1 pin 5 (MGPIO5) as unconnected. [InPlay IN100 pin assignments](https://www.inplay-tech.com/IN100_datasheet.pdf#page=12)

## Fold the Hagalu flex

The dimensions above are the projected footprints of the PCB after the programming tail is removed. They exclude the antenna wire, bond and stiffener tolerances. The square is 7.24 × 15.38 mm flat through the cut line, and the rectangle is 4.82 × 25.70 mm. `BEND START`, `BEND END` and `TAIL CUT` are on the PCB drawings layer. The strip stays the same width up to the tail flare.

Program the flat flex, trim the tail and attach the antenna before folding. Bring the radio bay below the harvesting bank, with the six photodiodes facing out toward the light. The antenna exits at the radio bay edge. Keep stiffeners and adhesive out of the 4.33 mm bend band. Only two straight outer-face power traces cross it. Use a smooth 180° static bend, with an inside radius of at least 1.32 mm for the nominal 0.11 mm stackup, subject to fab review. The electronics bay has parts on both sides, so confirm the folded gap and assembly sequence on a sample. [JLCPCB flex stackup and bend guidance](https://jlcpcb.com/blog/flex-pcb-stackup-design-guide)

## Bond the Irulu 337

Fit the cell with its negative cap facing the board, over the Ø1.60 mm negative epoxy land. The underside vias are tented. Keep a thin adhesive Kapton washer with a Ø1.80 mm opening and a Ø5.10 mm outside diameter for the first builds. It limits epoxy spread and protects the crimp and vias under the cell. The three circles on `B.Fab` show the aperture, nominal cell and washer. The `+` land maintains at least 0.10 mm of solder-mask web to neighboring openings for 1 oz green mask. [Renata 337 dimensions](https://www.renata.com/es-us/productos/bateras-de-xido-de-plata/337-oem/) · [JLCPCB rigid capabilities](https://jlcpcb.com/capabilities/pcb-capabilities)

1. Program and check the board before fitting the cell. Solder a fine insulated lead to the top `+` land, and attach the antenna to the separate `A` land. Inspect the positive lead joint and power the board from a current-limited 1.55 V supply through the programming tail before fitting the cell.
2. Seat the washer. Apply a small centered dot of silver epoxy through its opening and place the cell with a centering fixture. Keep the epoxy inside the aperture and away from the gasket.
3. Wrap the insulated lead over the board edge. Bond its stripped tip to the positive can sidewall with a separate small silver-epoxy dot. Keep the two bonds away from the cell gasket. Use an electrically insulating adhesive for strain relief.
4. Let the bonds cure, then verify polarity and voltage at the programming pads before cutting the tail. Repeat the voltage check under an advertising burst.
5. Apply compatible nonconductive conformal coating selectively to exposed wiring and its joints after cure and testing. Mask the cell seam, the antenna and any contacts you still need. The washer insulates the hidden bond area during assembly. [Renata safety guidelines](https://www.renata.com/en/downloadfile/designers-guide-safety-guidelines/?fileid=96c1f61102155fd67d31327f9a) · [MG Chemicals coating guidelines](https://mgchemicals.com/knowledgebase/white-papers/conformal-coating-guidelines/)

## Pad markings

The programming tails label the four contacts `RX`, `+`, `-` and `TX`. On Irulu 337, the positive lead and antenna attach on top, and `-` marks the central battery bond underneath. Hagalu marks its underside wire feed `ANT`. A solid, covered GND plane on each radio bay provides the monopole's RF return and stays with the tag after the tail is cut.

The new contact marks have 0.15 mm strokes. Several glyphs are shorter than JLC's published 1 mm text height. Check the printed silk in the CAM preview. [JLC rigid capabilities](https://jlcpcb.com/capabilities/pcb-capabilities/) · [JLC flex capabilities](https://jlcpcb.com/capabilities/flex-pcb-capabilities/)

## Plan the JLCPCB panels

For 100 tags of each flex form, use the [JLC stock and supervisor check](../docs/flex-stock.md). Run `python3 v9/check-stock.py` for the baseline BOM or add `--test-caps 5` for five marked C5 trial placements per Hagalu form.

Use the proven order of five customer panels with 20 tags each. Each material gets its own 5-column × 4-row panel and 5 mm handling rails.

| Board | 20-up panel | Production references |
|---|---|---|
| Hagalu flex, 2 mm row spacing | 74 × 94 mm | JLC publishes a 70 × 70 mm minimum and recommends 234 × 490 mm for production. The 74 × 94 mm repeat fits a nominal 3 × 5 arrangement on that sheet with 2 mm between repeats, before factory edge allowances. Use the 74 × 96 mm plan with 3 mm row spacing for a metal stiffener. [JLC flex panel guide](https://jlcpcb.com/blog/design-guidelines-flex-pcb-panels) |
| Hagalu square fold | 74 × 112 mm | The 3 mm metal-stiffener plan is 74 × 114 mm. The body support bridges sit on the harvesting bank, away from the bend. |
| Hagalu rectangular fold | 74 × 148 mm | The 3 mm metal-stiffener plan is 74 × 150 mm. The body support bridges sit on the harvesting bank, away from the bend. |
| Irulu 337 rigid, 2 mm row spacing | 74 × 72 mm | JLC publishes a 70 × 70 mm Standard PCBA panel minimum and suggests 150–200 mm per side for general assembly panels. The compact panel keeps the 100-tag run at five panels. [JLC assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities) · [JLC panel guide](https://jlcpcb.com/help/article/panelizing-your-pcb-for-assembly) |

Run `python3 v9/panel-plan.py` with KiCad's `pcbnew` Python bindings. It reads the saved board outlines and writes scaled placement drawings and JSON coordinates under `v9/generated-panels/`. Pass `--metal-stiffener` and a separate output directory to get the 3 mm flex layout. The plans show support bridges, tooling holes and fiducials, including local fiducials for flex. Use them to check the CAM panel before ordering. The drawings do not contain routed panel contours, rail copper, rigid breakaway drills, or Gerbers.

The rigid drawing uses narrow bridges to preserve the pilot panel's approach to breaking out tiny tags. Confirm these with JLC before CAM release because its nominal mouse-bite tab width is 5 mm. [Pilot panel](../panel/README.md) · [JLC rigid capabilities](https://jlcpcb.com/capabilities/pcb-capabilities/)

## Check the projects

The paired renders show the top and underside of each saved layout. Recreate them with `sh v9/render.sh` from the repository root using KiCad 10 and ImageMagick. Set `KICAD_CLI` if KiCad is installed in a custom location.

Run `sh v9/check.sh` after each change. It checks schematic ERC, PCB design rules, unrouted connections and schematic parity on all three projects. Pass a report directory as the first argument to retain the JSON reports there. Hagalu uses 0.30 mm copper-to-edge clearance for the flex outline. The other rules and net classes inherit the v8.3 defaults. Confirm the selected fabrication rules and stackups before releasing any board. [JLCPCB flex capabilities](https://jlcpcb.com/capabilities/flex-pcb-capabilities/)

Run `python3 v9/check-tail.py` with KiCad's `pcbnew` Python bindings to check Hagalu and Irulu 337 after simulated tail removal. On macOS, use `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9` if the system Python lacks the bindings. The script checks that the filled ground plane stays on the body, clips traces at each board's neck in temporary copies, and checks the surviving connections.

Run `python3 v9/check-mechanics.py` with the same bindings to check Irulu's single underside opening, via tenting, washer clearance and positive solder-mask web, plus each Hagalu strip's constant width, diode arrangement and bend clearance.
