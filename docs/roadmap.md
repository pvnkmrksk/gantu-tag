# Roadmap

Where gantu-tag goes after the v8.3 pilots. Written 19 November 2026, the day the first panels arrived. The order of
priority is **lighter, then simpler, then cheaper**: cost is already low, while mass decides which insects can carry a
tag.

## Where we are (20 Nov 2026)

First bench results from one Hagalu S6, run from RAM with a plain copper wire antenna:

| | Result | Design estimate |
|---|---|---|
| Find My | Picked up by passing iPhones and reported 3× in 20 min (±76–102 m) | — |
| Light for steady adverts at 3 s | **≈ 1.9 klx** (phone lux meter, desk lamp); patchy at ≈ 1.5 klx | ≈ 4.5 klx in daylight |
| Mass, tail cut, with ≈ 30 mm wire, no epoxy | **0.242 g** (Voltcraft, 1 mg resolution) | 0.19–0.21 g |
| RSSI on the bench | ≈ −40 to −57 dBm with the tag a few cm from the phone | — |

| Weighed | Advertising under 1.7 klx (nRF Connect, Find My payload) |
|---|---|
| <img src="photos/hagalu_s6_on_scale_242mg_2026-11-19.jpg" width="300" alt="Hagalu S6 with its wire antenna on a 1 mg scale, reading 0.242 g"> | <img src="photos/hagalu_s6_findmy_advert_1704lx_2026-11-19.jpg" width="300" alt="nRF Connect showing a Find My advert from the tag at -57 dBm, with a second phone reading 1704 lx"> |

**A walk through town (20 Nov 2026)** with two burned Hagalu tags running on light only: gantu_S6_01 on Find My
and Hagalu-002 on Hubble. Both were reported, including from inside a supermarket under ordinary shop lighting.
Find My gave well over a hundred sightings that afternoon (±73–102 m); Hubble gave 25 packets, each with the
relaying phone's location (±2.4 m on the packet shown) and the decrypted sensor payload. Screenshots are in the
[build guide](guide.md#8-follow-it).

Two things to resolve from this:

- **It runs in less light than simulated.** Either the photodiodes give more than the datasheet suggests, the
  supervisor's window is wider, or the phone lux meter reads high. A photodiode's short-circuit current under the
  same lamp settles it.
- **It is ≈ 35–50 mg heavier than estimated.** Weighing a bare board from the panel splits that between the board and
  the parts.

## Stage 0: bench work on the v8.3 boards (now)

### v8.3 checks before v9 layout

1. [ ] **Bring up Irulu.** Start in RAM at 0 dBm with one network, then try a real 337. The burst model gives a
   1.27 V minimum for a single advertising event at 0 dBm with 150 Ω and 55 µF effective C1. Measure CHIP_EN on
   V1 (1 MΩ) and V2 (100 kΩ) to choose the enable circuit. Test startup with three advertising sets through 150 Ω
   and 250 Ω on the 1.45 V bench supply, representing a half-used and a worn 337. Record the minimum VCC and
   whether all three sets transmit reliably through repeated starts to see if the 337 can support three networks.
   [Burst model](../irulu/docs/burst_sim.txt) · [Bring-up and CHIP_EN load test](../irulu/README.md#bring-up)
2. [ ] **Measure the dip per advert on S6.** Scope VCC at 0 and +4 dBm. Use the sag to estimate C1's effective
   capacitance, check whether a 47 µF 0603 has enough margin, and set the Hubble voltage threshold
   ([model](#spending-the-light-the-charge-model)).
3. [ ] **Weigh a bare board from the panel.** Compare a tail-cut bare Hagalu with the assembled stages to account
   for the unexplained 35–50 mg in the 242 mg sample and estimate how much flex will save. Repeat for Irulu and
   weigh the antenna, cell and cured epoxy separately where applicable. [Mass budget](v9-lightweight-study.md#hagalu-mass-budget)
4. [ ] **Compare one advertising channel with three at the same light.** On the same S6 or matched samples, hold
   the TX power and interval fixed and record VCC sag, successful adverts and report gaps. Repeat with the 47 µF
   swap to see which configurations it can support. Keep the 100 µF build as the reference.
5. [ ] **Test VCC-gated Hubble with Find My on one S6.** Run both networks in RAM from dark. Check that Find My
   starts, Hubble waits for enough charge, both networks receive reports, and the tag recovers after the light
   drops. Establish the bench baseline before trying the proposed +4 dBm settings.
   [Dual-network startup test](pi-bench.md#dual-network-startup-budget) · [why](#a-second-network)
6. [ ] **Compare antennas.** Test glued 0.10 mm nitinol against glued copper, and a dipole against a single wire.
   Compare RSSI at a fixed distance, then walk-away range at mounting height. Check how the wires and joints hold
   up to bending. [Antenna and joint test](#antenna-and-joints-without-solder)
7. [ ] **Qualify the DFN8 IN100.** Confirm allocation for assembly and demonstrate that it can be programmed and
   run in RAM using its own pinout. [Package and sourcing options](v9-lightweight-study.md#smaller-parts-for-both-tags)
8. [ ] **Resolve N6 or drop it.** Hagalu-005 went silent after its burn even on 3.3 V DC, and the model predicts
   lockup below about 5 klx. Check CHIP_EN and supply current before burning any remaining N6 tags. Drop N6 if
   it cannot start and recover reliably. [Hagalu-005 check](pi-bench.md#hagalu-005-n6-startup-check)

### Other v8.3 bench follow-ups

- [ ] **S6L baseline.** Keep the slow dawn ramp with VCC on the scope to check for lockup. Hagalu-003 (0 dBm, 3 s)
      and -004 (+4 dBm, 6 s) run on solar, and Hagalu-006 is the S6 comparison (0 dBm, 3 s). Keep Hagalu-006
      through -011 on S6, with Hagalu-007 trying +4 dBm in RAM. The remaining assignments depend on S6L and N6.
      Hagalu-018 to -020 stay unburned pending the N6 check. [Tag register](tags.md)
- [ ] **Voltage- or current-limited in dim light?** Watch VCC across C1 at ≈ 1.5 klx. Stuck just below the 1.69 V
      start level means voltage (more or better cells); rising past it and draining means current (bigger cells or
      smaller bursts).
- [ ] **Smaller Irulu C1.** After the 100 µF bring-up, compare the 47 µF 0603 on two battery tags under the same
      weak-cell conditions. Verify the first and subsequent adverts before shrinking C1.
- [ ] **Range, not RSSI:** walk-away test in the open with the tag at insect height, at 0 dBm and +4 dBm (the
      maximum). Also the time from first light to the first Find My report.
- [ ] **Coating:** light threshold and mass before and after epoxy over the photodiodes.
- [x] **Hubble:** Hagalu-002 burned on 20 Nov 2026 with VCC, temperature and advert count in the encrypted payload
      ([programming](programming.md#network-payloads), [record](tags.md)). On a walk the same evening Hubble
      reported it 25 times and decoded every packet.
- [ ] **Why the count stays at 0:** every packet checked from Hagalu-002 on its own reads **1.562 V and advert
      count 0**, even packets 4 s apart, and Hubble reports its uptime counter as 0 too. On the adapter (3.4 V) the
      count rose by one per advert. Either the IN100 restarts before each advert, or it doesn't keep its counters at
      this voltage. Run it from ≈ 1.6 V on the bench and watch. Meanwhile the rotating ID stays at period 0, so it
      doesn't rotate on Hagalu (like Find My's static key), and Hubble keeps decoding it. The likely reason is the
      start circuit itself: in dim light an S tag starts at 1.69 V, sends one advert and switches off, so every packet
      is the first after a start ([below](#what-each-variant-tests)). If VCC stays above 1.67 V in brighter light,
      the IN100 stays on and the count should climb. At the lamp ramp's brightest step (about 23.6 klx), Hagalu-003
      and -004 still restarted for every advert ([ramp](pi-bench.md#observed-solar-reception-gaps)). Later lamp
      runs show tags sending at exactly their programmed intervals, as if they stayed on
      ([two regimes](pi-bench.md#two-regimes-in-one-run)). Neither had VCC or the light at the tag measured. Decode
      Hagalu-002's packets locally in sun.
- [ ] **Power against rate, again:** a second balcony day with Hagalu-003 and -004 swapped in place, to separate
      +4 dBm from placement ([why](#detection-power-rate-and-channels)).

### What each variant tests

The panel carries several start circuits on the same copper because the IN100 datasheet leaves three things out:
how soon after CHIP_EN goes high it sends its first advert, the CHIP_EN level at which it turns off, and how much
current CHIP_EN draws. Each variant is a bet on one of them.

| Variant (on 2 panels) | Start circuit | What it tests | Where it stands (22 Nov 2026) |
|---|---|---|---|
| **Hagalu S6** (8) | The TPS3831 starts the IN100 once C1 reaches 1.69 V; C5 holds CHIP_EN through the advert's dip; R2 3.3 MΩ lets it fall in ≈ 1 s | The safe build, if the first advert comes straight after start. If it came one interval later, CHIP_EN would already be gone and S6 would be silent in dim light | Hagalu-001 advertises in patchy light (≈ 1.5 klx), where S6 restarts for every advert. That only works if the first advert comes at once, so S6 is the field build (inferred; watching VCC on a tail confirms it). Hagalu-003 and -004 back it: in bright lamp light they sent every ≈ 2.1 s, sooner than their 3 s and 6 s intervals, so the first advert comes before one interval has passed |
| **Hagalu S6L** (8) | The same, with R2 10 MΩ (≈ 3.3 s) | The fallback for a late first advert. Its own risk: if the IN100 stays on down to a low CHIP_EN, it sends a second advert, takes VCC under 1.1 V and locks until dark | The late advert it guards against doesn't seem to happen, so the lock is what's left to test. Hagalu-003 and -004 run on solar after their burns. In a dimming lamp ramp neither showed a second advert per start, but Hagalu-003 stopped first at 1.59 klx. Its 3 s interval is inside the ≈ 3.3 s hold, while 004's 6 s isn't ([ramp](pi-bench.md#observed-solar-reception-gaps)). Still to do: a slow dawn ramp with VCC watched on the tail. If it locks, make the rest S6 before burning (R2 to 3.3 MΩ, or a 4.7 MΩ stacked on R2 for ≈ 3.2 MΩ) |
| **Hagalu N6** (4) | No supervisor: R1 1 MΩ from VCC to CHIP_EN, with C5. The IN100 starts wherever its power-on reset lets go | Whether the start circuit can go (two fewer parts). Predicted to lock below ≈ 5 klx, and it needs CHIP_EN to draw under ≈ 0.5 µA | Hagalu-005 ran in RAM, was burned on 22 Nov and has been silent since, also on 3.3 V DC. The pre-burn CHIP_EN check wasn't recorded. Next: read CHIP_EN at C5 (≈ VCC means no load) and the supply current on 3.3 V ([check](pi-bench.md#hagalu-005-n6-startup-check)). Hagalu-018 to -020 stay unburned |
| **Irulu V1** (8) | R1 1 MΩ / C2 100 nF: CHIP_EN rises ≈ 0.1 s after the cell is fitted | The simple battery build: fit the cell and it runs | Waiting for cells. Its CHIP_EN load test needs no cell and answers N6's 1 MΩ question too |
| **Irulu V2** (8) | R1 100 kΩ / C2 10 nF and the OFF bridge on the tail: silent until the tail is cut | Cut-to-start, and the hedge if CHIP_EN loads a 1 MΩ enable (copes with a 150 kΩ pull-down or ≈ 5 µA) | Waiting for cells. Draws 15.5 µA while OFF is bridged (≈ 22 days on a 337) |

S6 ↔ S6L is one 0402 resistor and V1 ↔ V2 two, so whichever wins, every S tag and every battery tag can follow it.

## Detection: power, rate and channels

Written 25 November 2026. The aim is the most Find My reports from an insect that spends most of its time away from
people and only sometimes passes them, so a report a day already counts. Transmit power, interval and channels are
all OTP settings; the question is which one to spend charge on.

**The balcony run** ([record](pi-bench.md#south-facing-balcony-run-24-november-2026)), one tag per setting, one day:

| Tag | Board and setting | Pi receptions | Median gap | Find My, 5-min windows |
|---|---|---:|---:|---:|
| Hagalu-003 | S6L, 0 dBm, 3 s | 4,012 | 5.49 s | 41% |
| Hagalu-004 | S6L, +4 dBm, 6 s | 3,824 | 5.33 s | **57%** |
| Hagalu-006 | S6, 0 dBm, 3 s | 5,833 | 3.40 s | 40% |

- **Power helped; rate didn't.** Hagalu-006 sent about 45% more adverts than -003 and got the same coverage.
  Hagalu-004 sent the fewest and got the most.
- **The interval setting hardly mattered.** Hagalu-004's median gap is shorter than its 6 s setting, so it was mostly
  restarting for each advert, where the light sets the rate, not the interval. Over the day it sent only 5% fewer
  adverts than -003; under the lamp, where light alone set the pace, its gaps were 23–30% longer, and that is the
  better measure of what +4 dBm costs.
- **Find My doesn't report every advert.** About 4,000 receptions per tag became about 90 Find My observations. Near
  a phone that already hears the tag, more adverts add little; more finders in range add reports.
- **Caveats.** Hagalu-004's median RSSI at the Pi was 8 dB above -003's, twice the 4 dB setting, so placement or
  antenna adds to its lead. 57% against 41% over the same 100 windows is about two standard errors. The swapped
  repeat in Stage 0 separates the two. The tags' 0.5–1 °C temperature differences fit uncalibrated per-chip offsets:
  at ≈ 10 µW average the tag can't measurably warm itself, at either power.

**For an insect passing people**, the expected reports scale with the finders in range, times how long each stays in
range, times adverts per second. Range enters twice: a wider strip of passers-by and a longer pass for each. +4 dB
is about 1.6× the range in free space and 1.35× in clutter, so roughly 1.8–2.5× the reports for ≈ 20–25% fewer
adverts while the light sets the rate: still ≈ 1.4–2× ahead. Rate enters once, and in dim light the light sets it anyway.

**Channels.** Legacy advertising uses only channels 37, 38 and 39, and phones listen for Find My and Hubble only
there. One 31-byte advert lasts ≈ 0.4 ms per channel at 1 Mbps, and the IN100 sends all three within ≈ 1–2 ms. A
phone listens on one channel for a scan window (tens to hundreds of ms), then moves to the next. With three channels,
whichever one it's on hears the advert; with one, about a third of the time. Missed adverts come mostly from phones
that aren't scanning at that moment, not from the wrong channel. The estimate of ≈ 16 µC on three channels against
≈ 6 µC on one would offset the loss only if all the saving became rate; while the tag restarts for each advert,
part of each cycle is start-up, so the saving is smaller. Keep three channels unless the Stage 0 test says
otherwise.

### Spending the light: the charge model

[`advert_budget.py`](../hagalu/tools/advert_budget.py) ([output](../hagalu/docs/advert_budget.txt)) puts the
solar model's photodiode string and C1 (≈ 55 µF effective) together with the lamp ramp and the balcony logs. Its
numbers are estimates until the Stage 0 scope trace measures the dip per advert.

- **Charge per advert.** Fitting the lamp ramp's restart gaps gives ≈ 28 µC per start at 0 dBm and ≈ 36 µC at
  +4 dBm, if a white LED gives a third of daylight's photocurrent per lux (≈ 20 and 25 µC if a quarter). Taking off
  ≈ 4.5 µC of start-up leaves ≈ 24 and 32 µC per advert. **+4 dBm costs ≈ 27% more per advert** under either
  calibration. On 55 µF one advert drops VCC by ≈ 0.44 V at 0 dBm and ≈ 0.57 V at +4 dBm, about 3× the 0.16 V
  assumed from the 100 µF label. C1's real capacitance at 1.7–2.5 V is the biggest uncertainty here.
- **Three regimes.** In dim light the tag restarts for every advert, as fast as the light recharges C1 (≈ 14 s at
  2 klx, ≈ 2.7 s at 10 klx, ≈ 1.4 s at 20 klx, +4 dBm). The CHIP_EN hold sets a floor on how fast that can go: ≈ 0.6 s
  on S6, ≈ 1.1–1.7 s on S6L (balcony). In strong light the tag stays on at its set interval, and anything the light
  pays for beyond that interval charges C1 up towards the string's float voltage and is wasted.
- **The most the light pays for while staying on** (+4 dBm, 25 °C): ≈ 0.36 adverts/s at 10 klx, 0.84 at 20 klx,
  1.8 at 40 klx, 4.6 in full sun. It can stay on at all from ≈ 6 klx at 25 °C and ≈ 15 klx at 40 °C.
- **To use all the light, set the interval short.** Restarting already spends all the light; staying on at a long
  interval wastes what's left over. Find My at **1 s** keeps the tag restarting up to ≈ 24 klx (≈ 27 klx at 40 °C) and sending once a
  second above that. This needs **S6**: on S6L the ≈ 3 s hold lets two or three adverts follow each start, which
  takes VCC under 1.1 V in dim light (the lock).

**Default for field tags:** S6, Find My at **+4 dBm, three channels, 1 s**.

### A second network

Two advertising sets run on independent intervals ([bench notes](in100-config.md#stagger-find-my-and-hubble-adverts)).
While the IN100 stays on, jitter slides them past each other (closest pair seen: 13.5 ms). At start-up both sets
advertise within 1.6–2.5 ms whatever their order, and in dim light every advert is a start-up advert, so co-prime
intervals and set order can't separate them.

- **A packet cut short is harmless.** Each channel's packet stands alone; one cut off by a voltage drop fails its CRC
  and receivers ignore it. A restart is harmless too.
- **The lock isn't.** Two +4 dBm adverts after a start take ≈ 1.1 V off C1, from 1.69 V to ≈ 0.55 V, well under the
  IN100's 1.1 V. **Never run two ungated sets on Hagalu.**
- **Gate the second network on VCC.** A set can be triggered on VCC
  ([trigger settings](in100-config.md#other-settings-by-cfg-section)). Every start begins at ≈ 1.69 V, so a gate well
  above that never fires at a start. At **≈ 2.3 V** (55 µF) a Hubble advert leaves the tag on, and a Hubble and a Find
  My advert back to back stay clear of the lock. The gate moves with C1: ≈ 2.55 V at 45 µF, 2.15 V at 72 µF, 2.05 V
  at 100 µF.
- **When the gate opens.** With Find My at 1 s, VCC reaches 2.3 V from ≈ 24 klx at 25 °C (≈ 29 klx at 40 °C); with
  Find My at 3 s, from ≈ 10 klx (≈ 20 klx). In full sun the spare light pays for a Hubble advert every ≈ 0.3 s, and
  when a cloud comes VCC falls from 2.3 V to 1.67 V in ≈ 1 s at a 1 s Find My interval, so the gate closes before it
  matters.
- **Hubble's cap.** Hubble lists at most 1,024 adverts a day. A tag gated on sun sends a lot more than that at a
  short interval: 1 s for 1.5 h is 5,400. Set the Hubble interval from the hours of strong sun at the site, e.g.
  ≈ 11 s for 3 h, ≈ 22 s for 6 h, and ask Hubble what happens above 1,024 (a billing limit, a rejected packet, or a
  reused sequence number).
- **Steady sun keeps all three tags on.** On 25 November (Pi, per-minute receptions) Hagalu-003, -004 and -006
  sent at their set intervals in 80–97% of minutes from 13:30 to 15:00 CET (≈ 17 of 20, 9 of 10 and 17.5 of 20 a
  minute). In the rising and patchy light before that, -004 and -006 restarted faster than their intervals (-006 up
  to 90 a minute, ≈ 0.7 s; -004 up to 35, ≈ 1.7 s), while -003 (S6L, 3 s) never went above its interval rate: its
  hold keeps it on until the next advert. Neither day showed a lock: no tag dropped out while the others were
  sending, and the only long silences were at first and last light.
- **Untested:** whether the trigger is checked before the first advert after a start; whether a triggered set keeps
  advertising at its interval while VCC stays above the threshold; the zero-key first Hubble packet seen in RAM with
  two sets.

### A third network: Google's Find Hub

The IN100 has three advertising sets, so Find Hub (Google's network of Android phones) could be the third.
GoogleFindMyTools registers custom trackers with a fixed advertisement key (ESP32 and Zephyr firmware so far), much
as OpenHaystack does for Find My; a fixed Find Hub frame should fit an IN100 set. In most of the world Android
phones far outnumber iPhones. Two limits: by default Android waits until several phones have heard a tracker before
reporting it, which works against rare passes in the field, and the locations can only be read through the tool's
Python script. Gate it like Hubble, or, where Android dominates, swap it with Find My as the ungated network.
Hubble's satellites use their own protocol, so the IN100's ordinary adverts reach Hubble's phone gateways only.

## Stage 1: v9, flex and cell-specific layouts

Use the [v8.3 bench results](#v83-checks-before-v9-layout) to settle the reservoir, enable circuit, cell and
antenna before laying out the boards. [v9 lightweight study](v9-lightweight-study.md)

### Hagalu v9

- **Flex.** Target **0.11 mm polyimide flex** with a stiffener under the IN100 and crystal, **½ oz copper** and a
  hatched ground pour. Aim for **110 mg ready to mount**, pending the bare-board weigh-in. Confirm the thin
  stackup, copper weight, minimum panel size and chosen radio package in the assembly cart.
  [JLC flex capabilities](https://jlcpcb.com/capabilities/flex-pcb-capabilities) ·
  [JLC stiffener guide](https://jlcpcb.com/blog/pcb-stiffeners-guide)
- **S6 as the only planned start circuit.** Its short CHIP_EN hold suits fast advertising. S6L can hold the radio
  on through a second advert and risk lockup. Keep R2 so fitting 10 MΩ in place of S6's 3.3 MΩ still gives S6L
  with one resistor swap.
- **Radio and reservoir.** Use the 2.5 × 2.5 mm DFN8 IN100 if sourcing and programming pass. Start with **100 µF
  for C1** and carry a **47 µF 0603** variant only if the scope and channel tests show enough margin.
- **Light sensing.** Route one ADC input to a photodiode so Hubble can report a light reading independently of VCC.
- **Bench access and programming.** Add **VCC and CHIP_EN test pads** to the tail and retain programming pads for
  a pogo-pin jig.
- **Antenna.** Keep a glued **0.10 mm wire** as the baseline, choosing copper or nitinol from the bench results.
  Include one printed-trace antenna experiment on flex.
- **Optional light variants.** Keep six photodiodes on the reference. Try five for open daylight and two parallel
  strings of six for shade if the light measurements warrant separate builds.

### Irulu v9

Carry two cell options into layout. Use the enable circuit that passes the CHIP_EN and startup tests. Quote rigid
alongside flex for each option because rigid can support the cell and its contacts.

| Layout | Size and cell | Radio profile and target |
|---|---|---|
| **337 only** | ≈ 6 × 6.5 mm body | **0 dBm, one network**, ≈ **0.19–0.24 g** ready to mount |
| **Larger cell** | 7.9–9.5 mm cell family, with an insulated positive pad and a strap to the can | **+4 dBm, three networks**, aiming for months of life. Qualify startup and measure average current before estimating runtime. |

The 337 loses too much burst margin at +4 dBm as it wears. Use the larger-cell layout for that power level.
[Irulu burst model](../irulu/docs/burst_sim.txt)

### Settings and software on v8.3

- **Hagalu S6 target.** Find My at **+4 dBm**, **three channels**, every **1 s**. Gate Hubble at about **2.3 V**
  and set its interval from the daily hours of strong sun. Use roughly **11–22 s** as the lower bound for the
  expected light budget and lengthen the interval if needed. Validate in RAM before an OTP burn.
- **Irulu on a 337.** Use **0 dBm and one network** as the starting profile.
- **Planned tooling.** Add `tools/new_findhub_tag.py` for paired Find My and Hubble configurations, and add a
  per-set VCC gate to [`tools/combine_cfg.py`](../tools/combine_cfg.py). Both can be tested on v8.3 boards.

## Antenna and joints without solder

Soldering is the slowest and least repeatable hand step: a 31 mm wire onto a 1 mm edge pad on every tag, and on
Irulu a wire to a cell that must never be heated. Gluing is easier to do in bulk: dot epoxy onto a row of tags,
lay the wires in, and cure them all at once.

- **Silver conductive epoxy for every joint.** Two-part silver epoxy such as
  [MG Chemicals 8331D](https://mgchemicals.com/products/adhesives/electrically-conductive-adhesives/silver-epoxy/)
  ([datasheet](https://mgchemicals.com/downloads/category-data-sheets/CDS-ElectricallyConductiveAdhesives.pdf))
  cures in ≈ 6 h at room temperature or 10 min at 65 °C, with about 20 min working time. Its resistivity,
  ≈ 2 × 10⁻³ Ω·cm, is negligible over a 1 mm joint. It's already the method for Irulu's cell; use it for the
  antenna wires too.
- **Superelastic nitinol as an antenna candidate.** Nickel-titanium wire springs back straight after bending, where
  copper kinks and stays bent, and it is lighter. It can't be soldered without special flux (its oxide), which is
  one more reason to glue it. Sources sell 0.1–0.2 mm superelastic wire by the foot or on spools:
  [Nexmetal](https://nexmetal.com/products/nitinol-superelastic-wire),
  [Goodfellow](https://www.goodfellow.com/eu/nitinol-shape-memory-alloy-spooled-wire-1000069755) (0.125 mm),
  [McMaster-Carr](https://www.mcmaster.com/nitinol-wire). Pick an austenite finish (Af) below the field
  temperature, so it stays superelastic outdoors.

  | 31 mm arm | Copper | Nitinol |
  |---|---|---|
  | Mass at 0.1 mm | ≈ 2.2 mg | ≈ 1.6 mg |
  | Mass at 0.2 mm | ≈ 8.7 mg | ≈ 6.3 mg |
  | Extra loss at 2.44 GHz, 0.2 mm (estimate) | — | ≈ 0.2–0.4 dB |
  | Extra loss at 2.44 GHz, 0.1 mm (estimate) | — | ≈ 0.5–0.9 dB |

  Nitinol conducts about 50 times worse than copper, but at 2.44 GHz the current flows in a ≈ 9 µm skin, so the
  loss resistance of a quarter-wave arm is only 2–4 Ω against tens of ohms of radiation resistance. Estimates from
  skin depth; measure RSSI against copper on the same tag.
- **Stage 0 test.** Use two Hagalu and two Irulu with glued nitinol dipoles. Abrade the wire end just before gluing.
  Compare against glued copper at a fixed distance with the same geometry. Then compare a single wire with a dipole
  using the same material. Repeat the bend and joint checks before choosing the wire for the build guide.

## Stage 2: v10, chip-scale (toward the CTT class, 40–50 mg)

- **IN100 WLCSP10, 1.1 × 2.0 × 0.35 mm**, if JLC can source and place it.
- **0201 passives** (Standard PCBA places them) and the smallest 26 MHz crystal that meets the IN100's spec.
- **Hagalu:** fewer or smaller photodiodes, sized from the Stage 0 light measurements. Outdoors there is several
  times more light than the tag needs.
- **Irulu: a board no bigger than the cell.** The 337 is Ø 4.8 mm; with WLCSP and an 0603 C1 the board could be
  Ø ≈ 5 mm. The tag becomes "a 337 with a chip on it".

| | v10 target |
|---|---|
| **Hagalu** | ≈ 0.05–0.07 g |
| **Irulu**, without cell | ≈ 0.03–0.04 g |
| **Irulu** with a 337 | ≈ 0.16–0.17 g |

## The battery tag's floor

On the compact Irulu the **cell sets the mass floor**. A 337 (SR416) weighs about 0.13 g, about half of today's tag.
The model gives ≈ 57 days at 0 dBm and 3 s, enough for typical 1–3 week deployments. A larger cell gives the +4 dBm
variant more burst margin. Flex and chip-scale parts can bring the compact tag's electronics from ≈ 0.12 g to
≈ 0.03–0.04 g, putting the long-term total around 0.16–0.17 g with a 337.

## Cost

| | Now (per tag, parts + JLC placement) | Outlook |
|---|---|---|
| **Irulu** | ≈ €2.30 + cell | The IN100 (≈ $2.60) is most of it. The cell and choice of rigid or flex affect the total. |
| **Hagalu** | ≈ €7 | The six photodiodes (≈ $0.87 each) are most of it. Fewer or cheaper cells is the lever. |

The one-off fees (≈ €100 per order) are what dominate small orders; ordering 100+ tags spreads them.

## Ruled out

- **0.4 mm FR4 as a halfway step for Hagalu.** JLC makes 0.4 mm boards only with ENIG and not as panels, which
  makes assembly awkward, and it saves only a third of the board's mass.
- **A one-chip solar string (IXYS CPC1822).** Obsolete, in a heavy SOIC-8 package, and only ≈ 50 µA in direct sun.
- **Boost converters and supercapacitors** on Hagalu. More parts and more mass than the photodiode string they'd
  replace.
