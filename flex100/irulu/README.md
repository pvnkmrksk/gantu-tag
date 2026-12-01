# Irulu 337 activity tag

![The fabricated Irulu V1 and passive-motion revision at the same scale](pilot-comparison.svg)

Irulu keeps the working V1 radio, crystal, four original passives, antenna lands and four-hole programming jig. The new top-side parts are SW1, its 220 Ω series resistor R3, the 330 kΩ pulldown R2 and the 22 nF capacitor C3. All **ten** SMT parts are fitted on one side. The retained body is **7.26 × 8.59 mm**, measured at the **1.80 mm neck** with a nominal cut at board **Y = 104.96 mm**. The rounded component bay adds 0.03 mm of radial flex clearance to the pilot rim. [Fabricated Irulu V1](../../irulu/README.md) · [Pilot BLE record](../../docs/tags.md#irulu-001-find-my-baseline)

The [compact single-wire layout](../studies/irulu-monopole/README.md) moves Y1 down and places C3, R2 and R3 beside the switch in the old antenna area. Its [same-scale drawing](monopole-placement.svg) shows both layouts, the separate positive wire land and the antenna exit.

## Battery and antenna assembly

![Irulu 337 top-side wire lands, underside washer and cell polarity](battery-mount.svg)

Use a **Renata 337 / SR416SW**, 4.80 mm diameter and 1.65 mm thick. The small center cap is negative. The marked outer face and can sidewall are positive. The front VCC wire land contacts the original plated VCC via at (101.95, 97.70) mm. The original underside positive copper remains under coverlay. AE1 and AE2 retain their pilot positions on the component side, and the wire lands have no paste. [Renata dimensional drawing](https://www.microbattery.com/pub/media/tech-specs/Renata/REN337DS.pdf)

1. **Program and test before fitting the cell.** Support the flex on a carrier, power it at 1.55 V from a current-limited bench supply, and confirm a received BLE packet. Disconnect the supply before fitting the battery. The four programming holes and two probe dots, TP1 GPIO2 and TP2 EN, remain on the removable head.
2. **Fit one antenna wire.** Bond one approximately 31 mm length of 0.10 mm enamelled copper wire to AE1. Scrape and tin only the end required for the joint. Lead the insulated root straight over the adjacent edge and strain-relieve it there. Leave AE2 bare on the tag. Record the wire length and direction for the range comparison. Keep the exposed wire end clear of unrelated copper. [Pilot hand assembly](../../irulu/README.md#hand-assembly)
3. **Tack the positive lead at the outer end of BT1.1.** The angled 1.05 × 0.60 mm oval provides 0.553 mm² of copper and joins C1.1 on the same VCC net. With the unpowered flex supported on its carrier, pre-tin the stripped end of a fine insulated lead. Approach from the rim and tack it on the spot shown in the enlarged drawing. The Ø0.15 mm contact at board (102.18, 97.85) mm clears the C1 solder land by **0.655 mm** and the nominal via bore by **0.050 mm**. The bore carries VCC and its actual position and diameter can vary. Use little solder and keep the iron off C1. Inspect both C1 terminations, the wire joint and the covered underside of the via under magnification. Qualify the solder dwell on a first article and verify polarity and continuity before fitting the cell. [Murata MLCC hand-soldering guidance](https://www.murata.com/support/faqs/capacitor/ceramiccapacitor/mnt/0001)
4. **Align the washer and negative bond.** The rear GND copper is Ø2.60 mm with a deliberately reduced Ø2.00 mm coverlay opening. Center a **Ø5.10 mm OD × Ø0.90 mm ID** dielectric washer on this opening. Budget **0.10 mm radial error** for the finished aperture relative to the PCB axis, including its cut and placement. The washer covers the positive cell rim and both original GND via bores. Confine a small dot of ambient-cure conductive adhesive to the washer aperture, nominally **0.636 mm²**. Center the negative cap over it to within **0.15 mm** of the washer axis. Verify the cured joint spans the real washer/coverlay/cell gap. The 0.150 mm nominal clearance to the nearest drill falls to 0.035 mm allowing +0.08 mm hole diameter and 0.075 mm radial drilling error. Confirm that positional allowance with CAM and inspect a first article. [JLC flex drilling tolerance](https://jlcpcb.com/capabilities/flex-pcb-capabilities/)
5. **Secure and check the positive lead.** Bond its free end to the positive can with conductive adhesive, clear of the gasket and crimp. Strain-relieve the insulated lead and secure the cell independently with dielectric adhesive. Complete all soldering before installing the cell. After cure, confirm polarity with the programming fixture unpowered and compare reception against the pilot at the same power, orientation and receiver distance. [Renata handling guidance](https://www.renata.com/en/downloadfile/designers-guide-safety-guidelines/?fileid=96c1f61102155fd67d31327f9a)
6. **Test and trim.** While the head is attached, verify the motion counter on a real 337, including during advertising. Support the body and shear across the marked neck at Y = 104.96 mm. Inspect the edge for copper bridges and verify cell-powered reception and motion counting again.

## Motion input

A closure charges GPIO2 through the 220 Ω resistor. The shunt capacitor and pulldown hold the input long enough for the IN100’s deep-sleep edge counter to accept qualifying closures. A continuously closed switch draws approximately **4.69 µA at 1.55 V** through the resistor path. The fixture test uses **0.20 ms closed and 25 ms open** and checks for exactly one count per event. The switch may rest open or closed. Contact bounce, mounting orientation and weaker movements influence the observed activity index. Measure both quiet states and test all three axes before the 100-unit build. [Qualified timing bounds, parts stock and RAM diagnostic](../../docs/flex-sensing.md#irulu-motion-counter)

## Repeat the geometry checks

Use KiCad 10’s Python environment from the repository root. The drawing generator reads the saved PCB and embeds its SHA-256 in the SVG. The mechanical check includes the front-to-back VCC connection, conductor and plane clearance, the washer, and both original GND holes.

```sh
python3 v9/check-mechanics.py --irulu-flex flex100/irulu/irulu_337_flex.kicad_pcb
python3 flex100/irulu/refresh-mount.py
```

At 0.10 mm front-window expansion, the positive wire opening clears the nearest GND plane by **0.220 mm**, the RF trace by **0.943 mm** and the RF land’s opening by **0.515 mm**. The Ø2.00 mm rear negative window clears the nearest unrelated via (EN) by **0.449 mm**. Request the processed coverlay, fixture, panel and stencil plots before release. Inspect the positive joint and washer-to-hole registration on the assembled first article. [Manufacturing review](../manufacturing.md) · [Component stock](../../docs/flex-stock.md)
