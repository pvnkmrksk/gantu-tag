# IN100 Config Tool and CFG reference

The macOS IN100 Config Tool **4.0.0 (2026-10-30)** exports JSON with CFG `version: "3.17"`. I changed Advanced controls, saved and reloaded the exports, and ran synthetic configs through the installed RAM configuration compiler. The [payload reference](in100-manual.md) covers byte selection, scaling, and the fields found beyond InPlay's guide. The remaining verification is on the radio.

## Advanced Settings to CFG

Open **Application Settings → Advanced → Enter Advanced Mode**. Use **Add** to append a command, **Insert** to put it before the selected row, and **Delete** to remove a row. Click **OK**, then **Save**. To make the same changes directly, update these top-level fields in a copy of the CFG and use **Load**.

| UI control | JSON field | Values and effect |
| --- | --- | --- |
| Special Register Settings | `regSettingCust` | Ordered array of command strings. Comments survive Save and Load. |
| GUI RunTime Settings | `guiRuntimeCfg` | String of semicolon-delimited assignments. For example, `"tx_interval_max=45000;"` sets the desktop validation ceiling in milliseconds. Use `advSet[].interval` to change the requested interval. |
| Register value trigger enable | `regValTrigEn` | `0` or `1`. Reaches the Region 1 register-value-trigger flag. Global Trigger Settings continues to show the same sensor inputs with the flag enabled. |
| Key 1 and 2 not used | `r2Overlay` | `3`. Reuses those key slots in the eFuse layout. Key 0 remains available. |
| All keys not used | `r2Overlay` | `7`. Reuses all three slots. Save rejects configurations that need the disabled keys. With both overlay controls off, the export omits the field and the loader uses `0`. |
| Compact size for eFuse region 2 | `settingPolice` | `1` for storage first, `0` for power first. Changes the layout policy used to compile the configuration. |

`regSetting` is the tool-managed list of default register writes. The compiler reads an imported list, and a GUI save can regenerate it. Put custom commands in `regSettingCust` to preserve them across a GUI round trip. `custRegPattern.hubbleRotation127reset` is a separate Hubble-specific setting that can generate writes and enable register-value triggering.

`guiRuntimeCfg` also recognizes `gpio_limit` and `dfn8_limit` in the DFN8 pin checks, and `hubble_limit` in the tool's Hubble validation. The app contains a parser for `rpa_limit` with no call site found in this build. These keys affect the desktop tool's behavior. Evidence comes from `AdvancedSettingWidget` and the main window's configuration validation.

### Register commands

| Command in `regSettingCust` | Arguments |
| --- | --- |
| `write: BOOT EVENT SIZE ADDRESS VALUE` | Write a constant. `SIZE` is `0`, `1`, `2`, or `3` for one through four bytes. |
| `read-modify-write: BOOT EVENT SIZE ADDRESS VALUE MASK` | Masked constant update to the addressed register. Supply a nonzero mask and place the replacement bits at their target positions. |
| `delay: BOOT EVENT MICROSECONDS` | Delay for the specified interval. `20` means 32 µs. Positive delays through `ffffff` pass the GUI parser. |

Use hexadecimal arguments separated by spaces. The vendor examples use boot code `0` for cold, `1` for warm and `3` for either. Event `1` is wakeup. InPlay's trigger table includes peripheral-completion events and a before-sleep event. These events schedule commands within a wake cycle. Advertising triggers use a separate set of controls. [InPlay cached-data note, tables 1–3](https://github.com/NanoBeacon/config-files/tree/main/Store%20Cached%20Data#register-write-and-delay-commands).

Suffix a command with `@h` to place it before generated/default writes. Ordinary commands follow the generated writes, with the original relative order retained within each group. A generated write later in the same event can overwrite an `@h` write. The UI accepts a leading `register ` and strips it before saving. In a hand-written CFG use the forms above, since the compiler supplies that prefix. Lines beginning with `#` and trailing `#` comments survive Save and Load.

The stock parser recognizes the three commands above. The editor rejected a `shift:` probe, and the packet compiler has no general-purpose shift or arithmetic opcode. InPlay's word-copy engine can copy source registers into SRAM and shift the position of whole samples through a history buffer. To narrow a live value by eight bits, select its upper byte. ADC unit mapping gives finer control over the scale. [InPlay Config Tool User Guide, Advanced Settings](https://www.manualslib.com/manual/3441367/Inplay-Nanobeacon-In100.html?page=47), [InPlay cached-data note](https://github.com/NanoBeacon/config-files/tree/main/Store%20Cached%20Data#implementing-cached-data-feature).

### Other settings by CFG section

| UI or tool feature | CFG location and behavior |
| --- | --- |
| Advertising Data and Encryption | `advSet[].ui_format`, `payload[]`, `authEn`, `authKey`, `rot_exp`, `authSaltType`, `authSaltValue`, `authEaxCountType`, `authEaxCountValue`. Payload entries store an AD type, a length and hex or dynamic tokens. |
| Advertising Parameters and Advanced Advertising | `advSet[].interval`, `phyRate`, `chCtrl`, `randomDlyType`, `bdAddr`, `addrType`, `addrKey`, `staticAddrGen`, `addrGenInterval`, `cte` and `cteLen`. Advanced framing uses `isStandardBle`, `accessCode`, `header` and `headerMsb`. The loader accepts `addrType: "notPresent"` for custom framing. |
| Triggered advertising | `advSet[].advModeTrigEn`, `sensorTrigerSrc`, `gpioTrigerSrc`, `postTrigCtrlMode`, `postTrigNumAdv`, and `trigCheckPeriod`. The `globalTrigSetting` block holds `triggerEn`, `trig1Src` through `trig4Src`, `trig1Low` through `trig4Low`, and `trig2High` through `trig4High`. The UI offers VCC, temperature, ADC, 1-Wire and I²C inputs with choices depending on the slot. |
| ADC and measurement units | `adc[]` holds channel enable, pin power controls, skipped and averaged samples, and the unit mapping. Top-level `vccUnit` and `tempUnit` scale the on-chip sensors. `calibration` carries calibration inputs. |
| I²C slaves | `i2c`, `i2c2`, `i2c3` hold boot controls, power/pin/bus settings, read-data storage and the command sequence. The UI loader uses `memStoreLen`, `memStoreOffset` and `cmd`. The payload offset selects from that stored data. |
| GPIO, edge count, pulse and square wave | `gpio[]`, `edgeCount`, `pulse` and `sqWave`. Includes pin mode, pull, sleep latch, wakeup, advertising triggers, edge-count source, 1-Wire pulse timing and square-wave start/clear controls. |
| XO, Transmit, Keys and Product ID | `txSetting` holds `xoCap`, `xoStableTime`, `xoGm`, `txPower`, `txPaGain`, `sleepAftTx`, `custUUID` and optional `key0` through `key2`. |
| Watchdog and 32K RTC | `wdt` and `rtc`. The CFG stores watchdog enable, wake behavior and initial value, and RTC enable and clock selection. |
| RF Test and Advanced Debug | Live UART tools for RF test modes and register, memory or eFuse access. Their controls are outside the stored advertising CFG. |

The regular panels are covered in the InPlay guide. The vendor sample repository includes working I²C sensor and advertising configurations. [InPlay Config Tool User Guide](https://www.manualslib.com/manual/3441367/Inplay-Nanobeacon-In100.html), [InPlay vendor samples](https://github.com/NanoBeacon/config-files).

### Compare an additional control

Start with a key-free config. Save a baseline, change one control, confirm the editor with **OK**, and save to a second path. Compare the JSON and try the same change in a copy of the baseline. Reload and save it again to see what the tool normalizes. Keep these CFGs and any diffs containing private values in the ignored local key folder.

```sh
python3 -m json.tool --sort-keys before.cfg before.json
python3 -m json.tool --sort-keys after.cfg after.json
diff -u before.json after.json
```

## Reproduce the high-byte check

For a little-endian 16-bit SRAM value at `0x2F80`, `<REG2f81 1byte 0 0>` reads its high byte. For example, this Manufacturer Specific Data entry emits one dynamic byte after the two-byte company ID. Its `len` includes the AD type byte.

```json
{"len": 4, "type": 255, "data": "ffff<REG2f81 1byte 0 0>"}
```

In the UI, use **Advertising → Edit → Advertising Data → Custom → Settings → Manufacturer Specific Data → EDIT**. Register Read Data is in the Extended Data picker. The data text box also accepts the token directly. The GUI export, Load operation and raw preview preserved the explicit odd address. The preview mislabeled the flags on a one-byte field with a nonzero endian flag, so the [payload reference](in100-manual.md#transmitting-the-high-byte) uses the compiler's descriptors to report flag behavior.

Generate a key-free test CFG with [`tools/in100_msb_probe.py`](../tools/in100_msb_probe.py).

```sh
python3 tools/in100_msb_probe.py /tmp/in100-msb-1234.cfg
python3 tools/in100_msb_probe.py /tmp/in100-msb-00ff.cfg --value 0x00ff
python3 tools/in100_msb_probe.py /tmp/in100-msb-0100.cfg --value 0x0100
python3 tools/in100_msb_probe.py /tmp/in100-msb-ffff.cfg --value 0xffff
```

The CFG writes an aligned test word to the vendor's SRAM cache area on wakeup. It advertises the same word as two bytes in each byte order, then reads the base and upper byte addresses individually. The command prints the expected AD structure, including AD length and type. For `0x1234` the expected bytes are `0a ff ff ff 5a 34 12 12 34 34 12`. Across the `0x00FF` to `0x0100` boundary, the standalone low byte goes from `ff` to `00`, while the high byte goes from `00` to `01`. The GUI loaded and re-exported the probe, and the installed RAM compiler packed all four variants.

On a connected bench tag, load one file and choose **Run in RAM**. Check the raw advertising bytes using the [Pi bench runbook](pi-bench.md). Power-cycle before loading another variant. Once the SRAM byte read is established, compare a direct internal ADC or temperature register read with a word copied to SRAM.

### Select the middle byte of a 24-bit variable

The IN100 can read one byte at an explicit address each time it builds an advertisement. An aligned little-endian word at `0x2F80` stores its least significant byte there, its middle byte at `0x2F81`, and its most significant byte at `0x2F82`. The field `<REG2f81 1byte 0 0>` reads the middle byte. For I²C slave 1 with its receive buffer at the default `0x2300`, `<I2C1R1 1byte 0 0>` reads the second byte received. Byte 1 is the middle byte for either wire order in a three-byte binary count. Read all three from a single snapshot when events can arrive between reads. [InPlay register and I²C cache examples](https://github.com/NanoBeacon/config-files/tree/main/Store%20Cached%20Data)

```sh
python3 tools/in100_msb_probe.py /tmp/irulu-sram24.cfg --word24 0x12a5e7
python3.12 -B tools/inspect_in100_gpio_count.py
```

The first command generates a key-free local BLE fixture. It seeds the SRAM word on wake, reads it as three bytes, then reads its high, middle and low addresses individually. The expected manufacturer data after marker `5e` is `e7 a5 12 | 12 a5 e7`. The same compiled fields select the correct bytes in an offline check using `0x000000`, `0x00FFFF`, `0x010000`, `0x12A5E7` and `0xFFFFFF`. Each RAM and OTP layout used 183 of 256 words. These are compiler results. Local reception on silicon still needs a RAM trial.

The second command inspects the installed macOS Config Tool 4.0.0 and its bundled IN100C0 compatibility module. The standalone packer encodes the GPIO counter as source `0x1D` with length and flags. A direct register field uses source `0x1F` and includes its address. The vendor C host sample also handles `ADV_DATA_TYPE_GPIO_CNT` without writing any register address to its descriptor. The `msb_lsb_sel` member is one bit, and the normal EDGE fields leave it zero. `0x32EC` and `0x0B40` are configuration writes. The compatibility module programs the count limit at `0x32F0`, and both implementations use `0x32F4` for square-wave configuration. None establishes a live GPIO2 readback address. [Offline inspection tool](../tools/inspect_in100_gpio_count.py) · [InPlay Host Controller API, `nano_bcn_dev.c` and `nano_bcn_rgn3.c` in the sample archive](https://github.com/NanoBeacon/config-files/tree/main/Host%20Controller%20API)

One other counter has a named read address. The packer maps `QDEC` to `0x1380`. The compiler defines a fixed **two-byte** quadrature result and omits it from the field picker. `0x1381` addresses the second byte of that separate result. The compiler also accepts a one-pin quadrature sequence using GPIO2. Its physical count per pulse, retention and direction on Irulu C1 remain unverified. [InPlay family product brief](https://www.inplay-tech.cn/uploads/20211112/496e9561eb2db6a313ed820cd69b4cbb.pdf) · [Config Tool field definitions](in100-manual.md)

To compare the two sources on the same board, generate `python3 tools/in100_msb_probe.py /tmp/irulu-qdec.cfg --compare-qdec`. This local BLE fixture enables the native rising-edge counter and uses the one-pin decoder state table `[0, 1]`. Pause a known GPIO2 pulse train after 255, 256 and 257 rising edges from a recorded baseline and inspect the advert at each stop. After marker `5f` the fields are native EDGE (three bytes, least significant first), quadrature (two bytes, least significant first), then the independent byte at `0x1381`. Compare the last byte with the second quadrature byte and then with the middle of EDGE. Record the initial offset and repeat across sleep. An agreement through this carry would establish behavior for that test sequence. The compiler packed both layouts in 180 of 256 words. This experiment gives no address for the third native count byte.

### Identify a possible GPIO counter register on C1

The Host Controller API Guide names 15 distinct register bases in §3.3. In the six library C files in InPlay’s published host sample ZIP, the UART read/write and Region 2 register-write helpers use 43 distinct literal address operands. Six overlap the guide. This includes configuration writes, one decimal literal `3300`, and only two direct UART read examples (`0x10B0` and `0x10E0`). The number of implemented registers and the subset suitable for reading remain unknown. [Host Controller API Guide, §§3.1 and 3.3](https://raw.githubusercontent.com/NanoBeacon/IN100-Host-Controller-Sample/39a1c8f4671c8e44048339596c087b5cfbc3cb95/NanoBeacon%20Host%20Controller%20API%20Guide.pdf#page=5) · [InPlay host C sample ZIP](https://github.com/NanoBeacon/config-files/blob/21ff805b1db55cc94188e054828b3aca1fd0c2e0/Host%20Controller%20API/IN100_Host%20Conroller_Sample_C_Code.zip)

The Config Tool 4.0.0 register-read dialog accepts an upper boundary of `0x4000`. There are 4,096 four-byte-aligned starts below it and one at the boundary. The UART command carries a 16-bit byte address, so its full encoding spans 16,384 aligned word starts. At an assumed 100 completed reads per second, those two windows would take about 41 seconds and 2 minutes 44 seconds per snapshot. Unmapped accesses, timeouts and the availability of an awake host-controlled device determine practical coverage. The separate SRAM command addresses 32-bit words by index. Run `python3.12 -B tools/inspect_in100_gpio_count.py` to verify the installed GUI check and advertising descriptors offline. [SDK register and SRAM address increments](https://github.com/NanoBeacon/IN100-Host-Controller-Sample/blob/39a1c8f4671c8e44048339596c087b5cfbc3cb95/nanobeacon/src/nano_bcn_rgn1.c#L41-L51)

InPlay technical support can confirm whether a readable alias exists. Ask “For IN100-Q1-R-RC1I, can Advanced Register Read or the register-copy engine read the live 24-bit GPIO edge count exposed as advertising source 0x1D? Which address, access width and byte order apply? Does a read clear or latch it? If the value is only available to the packet engine, can it be copied once to retained SRAM?” [InPlay advanced settings, §2.8](https://inplay-tech.com/api/storage/public-objects/downloads/manuals/2026-10/NanoBeacon_IN100_Config_Tool_User_Guide_EN.pdf#page=48) · [InPlay support](https://www.inplay-tech.com/contact)

For empirical discovery, collect several snapshots of the same readable words with a blank, continuously powered C1 test tag. The vendor host API has separate register and SRAM read commands. If a verified read-only register list is available, use it for register snapshots. Ordinary RAM snapshots can also reveal a usable shadow. Keep the two address spaces in separate captures. Register `0x0A10`, bit 31, is the instantaneous level at GPIO2 and makes a control for checking the debugger. An acknowledged UART read on the awake host-controlled fixture is needed. Reconnecting after a power cycle loses the count. The normal autonomous Irulu firmware can go to sleep and stop answering UART. [Host guide, GPIO2 pad register](https://raw.githubusercontent.com/NanoBeacon/IN100-Host-Controller-Sample/39a1c8f4671c8e44048339596c087b5cfbc3cb95/NanoBeacon%20Host%20Controller%20API%20Guide.pdf#page=10) · [Vendor UART read implementation](https://github.com/NanoBeacon/IN100-Host-Controller-Sample/blob/39a1c8f4671c8e44048339596c087b5cfbc3cb95/nanobeacon/src/nano_bcn_serial_protocol.c#L408-L425) · [Bench connection and RAM behavior](programming.md)

1. Apply measured, rail-level pulses to an undriven GPIO2 on a cell-free, 1.55 V bench fixture. For a populated motion circuit, stimulate its sensor input and count the conditioned edges at GPIO2. Pause with GPIO2 low at each reading. Keep all automatic clears disabled. Use full native EDGE reports to verify the reference count, including the initial baseline. [Input timing and fixture](flex-sensing.md#verify-on-the-bench)
2. Pause on both sides of `0x0000FF → 0x000100` and `0x00FFFF → 0x010000`. Add `0x010203` and `0x020103` so all three bytes differ and the high byte exceeds one. Also record a repeated reading after a no-pulse delay. Record the **numeric 32-bit word** shown by the vendor API or debugger for each address at every stop. Save a private CSV with header `edge_hex` followed by one hexadecimal address per column. All cells are hexadecimal. Enter `010203` for a native little-endian packet showing `03 02 01`.
3. Run `python3 tools/match_in100_edge_reads.py /path/to/readings.csv`. It reports every word containing a matching middle byte and whether the adjacent lanes also match the whole count. Lanes refer to bits in the displayed word. A match ranks a candidate for a direct byte-read test. A missing match applies only to those words and the packed layouts tested. [Offline matcher](../tools/match_in100_edge_reads.py)
4. Distinguish a live value from the previous packet. For example, pause at `0x0201FC`. With no packet being built and the chip awake, apply seven measured pulses. Read the candidate **before** another native EDGE packet is built. Its middle byte should already have changed from `01` to `02` (count `0x020203`). Then check the reference. RF silence alone does not establish a pause in packet construction. An independent alternative is to start a fresh RAM run advertising only the candidate's middle byte, omit native EDGE from every set, and compare with measured input across both carries. Repeat across sleep at the intended advertising interval. Either successful test can establish a usable alias under its tested conditions. A continuously refreshed shadow can still behave identically to the physical counter.

## Send a held reading through three Find My identities

One IN100 CFG contains three 31-byte OpenHaystack adverts. Each has its own public key and Bluetooth address. Each uses byte 6 of the advert as its status. Register the matching private keys as three Find My devices in Gantumoote, label them **HIGH**, **MIDDLE** and **LOW**, and leave their status format raw. Reports can arrive in any order. [Gantumoote Find My setup](https://github.com/pvnkmrksk/gantumoote#apple-find-my)

| Find My identity | Bits of the held word | SRAM field | Expected status for `0x12A5E7` |
|---|---|---|---|
| HIGH · set 1 | 23–16 | `<REG2f82 1byte 0 0>` | `0x12` |
| MIDDLE · set 2 | 15–8 | `<REG2f81 1byte 0 0>` | `0xA5` |
| LOW · set 3 | 7–0 | `<REG2f80 1byte 0 0>` | `0xE7` |

Use a dedicated trio of identities. Generate them once in a new private directory, or use three existing bench key files. For the prepared bench set, the filenames under `keys/findmy-three-bytes/` are `high.keys`, `middle.keys` and `low.keys`.

```sh
run_dir=keys/my-three-byte-bench
mkdir -m 700 "$run_dir"
for role in high middle low; do
  GANTU_FETCH_DIR='' python3 tools/new_findmy_tag.py "$role" --out-dir "$run_dir"
done
python3 tools/in100_findmy_bytes.py make "$run_dir/known-word.cfg" \
  --keys "$run_dir/high.keys" "$run_dir/middle.keys" "$run_dir/low.keys" --word 0x12A5E7
python3 tools/in100_findmy_bytes.py decode --high 0x12 --middle 0xA5 --low 0xE7
```

**First RAM trial.** Use a continuously powered blank bench tag. Load the combined `known-word.cfg`. Check byte 6 in the Pi's local capture for each address, then compare the raw status from each Find My identity. The previous paired Irulu observations verified `26`, `27` and `2A` hex. This trial exercises both upper bits. For byte ordering at a carry, repeat with separate `--word 0x00ffff` and `--word 0x010000` files. [Irulu-001 paired observations](tags.md#irulu-001-find-my-baseline) · [Pi bench](pi-bench.md#check-ble)

**On the bare IN100**, use `--temperature` in place of `--word 0x12A5E7` and choose a new output filename. On a room-temperature bench, a die-temperature trigger above 0 °C requests the conversion. Before the first sleep, the config copies one word from InPlay's temperature-result address `0x073C` into retained SRAM at `0x2F80`. All three identities read from that copy. Only the **low 16 bits** have a defined temperature meaning. In Python, `int.from_bytes(bytes([middle, low]), "big", signed=True) * 0.01` gives °C. Warm the tag while it stays powered to check the reading holds. Cold-start it again to acquire the warmer reading. [InPlay's temperature register-copy example](https://github.com/NanoBeacon/config-files/tree/main/Store%20Cached%20Data#on-chip-temperature-sensor-example)

**For a 24-bit rising-edge count**, `--s35770` targets an external ABLIC S-35770 already powered and counting on CLKIN. The existing Gantu boards do not include this part. On a QFN bench fixture, connect SCL to MGPIO5 and SDA to MGPIO7 with I²C pull-ups appropriate to the common supply. The IN100 reads I²C address `0x32` in one three-byte burst on cold boot. HIGH, MIDDLE and LOW take offsets 0, 1 and 2 of the same read at `0x2300`. The counter pauses during bus access and can miss transitions during that interval. To test, stop the input at `0x00FFFF`, acquire all three reports, add one edge, then cold-start only the IN100 for the next acquisition. [ABLIC S-35770 datasheet, pp. 11 and 16](https://www.ablic.com/en/doc/datasheet/counter_ic/S35770_I_E.pdf#page=16) · [InPlay I²C storage](https://github.com/NanoBeacon/config-files/tree/main/Store%20Cached%20Data#i2c-data-example)

For the built-in GPIO edge counter, the Config Tool 4.0.0 compiles `EDGE` with a length and endian flag. Adding `SPST-` takes the same native GPIO-count path. Neither provides the middle-byte offset. The bundled IN100C0 compiler identifies `0x32F0` as the count **limit**. The live count's register address remains unverified. The native three-byte GPIO fixture provides a reference for testing a future readback address. [GPIO edge fixture](#verify-the-one-byte-field-on-the-bench) · [InPlay host API sample](https://github.com/NanoBeacon/config-files/tree/main/Host%20Controller%20API)

**Startup and report matching.** The two acquisition profiles use manufacturer ID `FFFF` during cold startup. The cold temperature-qualified TX or I²C completion arms `004C`. A warm wake publishes that ID after the first sleep. Check this transition locally. If the cold acquisition never arms the ID, the device can keep advertising `FFFF`. For the external counter, verify the I²C ACK and a known count as well. Keep the IN100 powered throughout one report collection. A power interruption or change of CFG starts a new run. Find My observation times can be rounded to 10 seconds, and a finder may hear only one set. A missing identity leaves the result incomplete.

For a saved Gantumoote Apple fetch batch, pass the actual device IDs and the observation window of **one known, uninterrupted run**. Use a window inside the run, clear of startup and shutdown. The decoder groups by identity and rejects missing or conflicting bytes. Keep the batch in the private run directory.

```sh
python3 tools/in100_findmy_bytes.py reports "$run_dir/batch.json" \
  --high HIGH_DEVICE_ID --middle MIDDLE_DEVICE_ID --low LOW_DEVICE_ID \
  --start 2026-11-30T12:00:00+01:00 --end 2026-11-30T12:10:00+01:00
```

The installed InPlay compiler packed all three prepared CFGs into both RAM and OTP layouts offline. Each encoded three distinct 31-byte Find My frames. The configs reuse the three unused AES key slots with `r2Overlay: 7` to fit the packet tables and register writes. They inherit 3 s, 0 dBm and XO cap code 8 from the public bench template. To repeat the packing and byte-position checks on macOS with Config Tool 4.0.0 installed, run the following from the repo root. Three-set radio timing, startup acquisition and end-to-end Find My status delivery still need the RAM trial.

```sh
run_dir=keys/findmy-three-bytes
python3.12 tools/check_in100_findmy_bytes.py "$run_dir/known-word.cfg" \
  "$run_dir/temperature.cfg" "$run_dir/s35770-edge.cfg" \
  --keys "$run_dir/high.keys" "$run_dir/middle.keys" "$run_dir/low.keys"
```

The checker derives each advertising public key from its private key, verifies its SHA-256 report lookup hash, and checks the matching address, key bytes and status position in the compiled sets. It prints only the filename and check results. The known-word trial expects HIGH = `12`, MIDDLE = `A5` and LOW = `E7` in hexadecimal. It takes one report from each identity for the same held sample to recover `0x12A5E7`.

### Choosing an activity counter for the 337 cell

The current 1.55 V Irulu 337 flex uses the Hanxia HX-0805-C2 contact (C42371121), a 220 Ω series resistor, a 330 kΩ pull-down and a 22 nF capacitor. Earlier work considered a flip-flop and buffer to shape the pulse. For bench wiring and assembly, follow the passive circuit in the flex board files. Contact bounce and closely spaced closures affect the count, and sensitivity to the intended movement needs a mounted test. Hanxia specifies a 200,000-cycle mechanical service life. [Circuit and parts table](flex-sensing.md#irulu-motion-counter) · [Hanxia specification, pp. 2–5](https://datasheet.lcsc.com/lcsc/2410281656_hanxia-HX-0805-C2_C42371121.pdf)

InPlay documents deep-sleep counting and up to three payload bytes. Both the high and low levels must last longer than 1 ms. Use a continuously powered IN100, pull-free GPIO2, rising edges, and all three automatic clears disabled. Periodic advertising lets the counter collect edges between transmissions. For a radio transmission on motion, separately configure GPIO2 as a rising-edge advertising trigger for the intended set. [InPlay GPIO trigger example](https://github.com/NanoBeacon/config-files/tree/main/GPIO%20Tutorial#adv-trigger) A diagnostic advert containing `<EDGE 3byte 0 0>` carries the full count in little-endian order. The maximum representable value is `0xFFFFFF` (16,777,215). The guide leaves the behavior of the next edge unspecified. To distinguish wrap from saturation, compare local diagnostic adverts before and after the 16,777,216th qualified edge from zero, with the input paused for each reading. [InPlay guide §2.3, Figure 37](https://cdn.sparkfun.com/assets/b/e/d/a/f/NanoBeacon_Config_Tool_User_Guide_EN.pdf#page=37) · [InPlay signal-generator demonstration](https://www.youtube.com/watch?v=ORnnK39E304) · [Key-free RAM fixture and procedure](flex-sensing.md#verify-on-the-bench)

ABLIC does explicitly document that the S-35770 increments on a rising edge, returns to zero after `0xFFFFFF` and toggles its LOOP pin. Its I²C read returns HIGH, MIDDLE, LOW in one transaction. Its minimum supply is 1.5 V. On 30 November 2026 JLC's public assembly inventory showed zero units for C2666930 and C29152510. The S-35770 profile above is a register-read example for a suitably powered fixture. For a small raw-cell MEMS trial, the ADXL367 can signal activity bouts on a pin to the IN100, with thresholds that can be tuned on the mount. [ABLIC pin functions, p. 5](https://www.ablic.com/en/doc/datasheet/counter_ic/S35770_I_E.pdf#page=5) · [ABLIC read timing, p. 16](https://www.ablic.com/en/doc/datasheet/counter_ic/S35770_I_E.pdf#page=16) · [ADXL367 activity configuration](https://www.analog.com/media/en/technical-documentation/data-sheets/adxl367.pdf#page=24)

**Stocked external register example for a higher-voltage board.** TI's SN74LV8154PWR (C2675496) counts rising edges and provides a separate 32-bit output register. TI §8.3 describes joining the two count clocks and connecting RCOA to the counter B enable. One rising edge on RCLK captures both halves. An NXP PCA9555APW,118 (C2652295) can drive the latch and byte selects from one port and read the eight data pins on the other over I²C. For example, connect the eight counter outputs to expander port 0 and use port 1 for control. Write port 1 through register `0x03` and read port 0 at `0x00`. GBL selects bits 23–16, GAU selects 15–8, and GAL selects 7–0. A captured `0x010203` then reads as `01`, `02`, `03` in that selection order. Beyond `0x00FFFFFF` the underlying counter continues to `0x01000000` and the three low bytes read `00 00 00`. This directly counts qualified input pulses irrespective of their origin. A new board could put both ICs and the IN100 on a common 3.0 V rail. JLC showed 737 counters and 6,536 expanders in public assembly stock on 30 November 2026. This option requires a new board and a different IN100 I²C sequence from the ABLIC profile. Respect TI's count-clock-to-latch setup time when taking the snapshot, allow all byte selects to go inactive between reads, and check total standby current. This circuit has not had a hardware trial. [TI counter §8.3 and function table](https://www.ti.com/lit/ds/symlink/sn74lv8154.pdf#page=9) · [NXP expander port registers](https://www.nxp.com/docs/en/data-sheet/PCA9555A.pdf#page=6) · [JLC counter](https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode=C2675496) · [JLC expander](https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode=C2652295)

Refresh exact JLC assembly stock for the switch, logic, passives and counter alternatives from the repo root. The plot requires matplotlib. Compare the intended parts against the BOM and placements inside the actual assembly ZIP before ordering. [JLC switch listing](https://jlcpcb.com/partdetail/Hanxia-HX_0805C2/C42371121) · [Stock runbook](flex-stock.md#irulu-motion-parts)

```sh
python3 v9/check-stock.py --motion-only --plot /tmp/irulu-motion-stock.png
```

### Small counting companions for the 1.55 V cell

An external EEPROM would need another device to count every edge and write the result. For a count that can restart on battery replacement, the companion can instead hold a 24-bit count in powered memory and return a frozen copy over I²C. Define the byte order once. For example, a single read returning `12 A5 E7` puts the middle byte at receive-buffer offset 1. The IN100 then reads that cached position for each local advertisement until the next acquisition.

| Part | Package | Counting and readout | JLC public assembly stock on 30 November 2026 |
|---|---|---|---:|
| Renesas SLG47512V, C6228905 | 1.6 × 1.6 mm | Raw 1.0–1.65 V. Configurable 16-bit and 8-bit counter logic with I²C readback. Cascading, snapshot consistency and the actual design current need verification. | 0 |
| Renesas DA14531-00000OG2, C509078 | 2.0 × 1.7 mm WLCSP | Clocked wake-up counter plus firmware in the programmable companion | 4 |
| Renesas DA14531-00000FX2, C509077 | 2.2 × 3.0 mm QFN | Same counter and I²C target with more accessible pins | 6,148 |

The DA14531 is a prototype option for volume sourcing. Its eight-bit wake-up counter handles qualified edges in sleep. Firmware must extend it to 24 bits, service rollover in time and latch one consistent value for the I²C target. Use retained RAM if counting only while powered. This adds companion firmware, an external boost inductor and a wake-before-read sequence. At 1.5 V and 25 °C, Renesas lists 1.2 µA typical in extended sleep with 20 KiB retained and the specified RC clock configuration. Wakeups and I²C add current. Rev. 3.8 Table 5 specifies 1.10–1.60 V at the boost input, while the hardware guide describes a 1.65 V upper limit. Check the actual fresh-cell maximum. Verify the low-level bus voltages at 1.10 V and wake-to-read timing before laying out a production board. [Renesas DA14531 operating and sleep tables](https://www.renesas.com/en/document/dst/da14531-datasheet?r=25441841#page=34) · [Single-cell circuit](https://www.renesas.com/en/document/apn/b-075-da14530531-hardware-guidelines) · [Renesas I²C target example](https://github.com/renesas/ble-sdk6-examples/tree/main/interfaces/I2C-Master-Slave) · [GreenPAK datasheet §15.4.8](https://www.renesas.com/en/document/dst/slg4751213-datasheet#page=119)

To update just these listings, run `python3 v9/check-stock.py --motion-only C6228905 C509078 C509077 --plot /tmp/irulu-counter-companions.png`. [JLC QFN](https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode=C509077) · [JLC WLCSP](https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode=C509078) · [JLC GreenPAK](https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode=C6228905)

## Stagger Find My and Hubble adverts

The IN100 can run both networks from one tag on **independent intervals**. Each configured set has its own address, payload, interval and channel selection. TX power and other radio settings, GPIO configuration, and measurement units are shared.

Use the existing [combiner](../tools/combine_cfg.py) with two single-set CFGs. This example uses Find My at 3 s and Hubble at 10 s. Set the Hubble interval when generating its input so the rotation timer is recalculated. Run these commands from the repo root and keep the keyed files in the private directory.

```sh
keys_dir="${GANTU_KEYS:-$HOME/gantu-keys}"
python3 tools/new_hubble_tag.py my_tag --interval 10 --out-dir "$keys_dir"
python3 tools/combine_cfg.py "$keys_dir/my_tag.findmy.cfg" "$keys_dir/my_tag.hubble.cfg" \
  --interval1 3 -o "$keys_dir/my_tag.dual.cfg"
```

On Hagalu-006 in RAM on 21 November 2026, both networks received this 3 s / 10 s setup. While the chip stayed powered, jitter let the two schedules slide past each other. The closest recorded pair after startup was 13.5 ms apart in the 150 s capture. On power-up both sets advertised within 1.6–2.5 ms of one another in the recorded trials. Reversing set order still produced back-to-back startup adverts. The CFG exposes per-set intervals and random delay, with no verified fixed phase or cold-start offset. A larger `randomDlyType` is jitter. Triggered advertising can wait for an external event. The Advanced `delay:` command delays a scheduled register sequence and has no per-set selector.

`advSet[].interval` is in milliseconds. The installed compiler converts it to 625 µs ticks. For example, 3.000 s and 6.100 s compiled exactly. With an ideal common start and no jitter, those schedules coincide again after 183 s, but their first events after startup near 6 s are already only 100 ms apart. A long exact repeat period gives no minimum separation, and each cold start brings the first pair together again. The current Hubble generator's `--interval` accepts whole seconds. A hand edit of the Hubble interval also needs the matching EID reset count calculated by the [Hubble generator](../tools/new_hubble_tag.py).

Hagalu's solar design can cold-start for each advert in dim light, so two intervals alone cannot spread the startup load. For a dual-network bench trial, measure the supply through startup and try the combiner's per-set channel options if charge is tight. The RAM trials also emitted a zero-key first Hubble packet with Hubble alone and in either set order. A burned Hubble-only tag has sent a valid first packet. Dual-set OTP startup remains unverified. [Bench notes in the combiner](../tools/combine_cfg.py), [InPlay Config Tool User Guide, advertising parameters](https://www.manualslib.com/manual/3441367/Inplay-Nanobeacon-In100.html).

### Irulu-003 OTP startup

![Irulu-003 OTP startup plot of Find My and authenticated Hubble reception](../site/lab-records/2026-12-02-irulu-003-otp-startup.png)

On 2 December 2026, following the OTP burn, the keyed Pi log first received Find My at 05:05:48.143 CET and Hubble at 05:06:07.094 CET. The gap was 18.951 s. The Hubble packet authenticated with the configured key and carried advertising count 1.

With a raw HCI capture already running, the operator cycled power on the burned tag. The first received Find My packet was at 05:07:12.387550 CET. The first authenticated Hubble packet came 37.972 s later and carried count 2. The raw startup window contained no count-0 Hubble packet, no packet authenticating with the all-zero key, and no earlier unmatched Hubble service packet from the same address. Counts 0 and 1 were absent from the capture, so the trace leaves the timing of the first physical Hubble transmission open. The time reference is the first packet heard by the Pi, with no electrical power-on signal or VCC trace.

Both advertising sets were received with the radio configured for **+4 dBm**. The assembled tag with its wire antenna is shown on the scale at **0.273 g** and alongside a millimetre ruler.

<a href="../site/lab-records/2026-12-02-irulu-003-scale.jpg"><img src="../site/lab-records/2026-12-02-irulu-003-scale.jpg" width="250" alt="Irulu-003 on a scale reading 0.273 grams."></a>
<a href="../site/lab-records/2026-12-02-irulu-003-ruler.jpg"><img src="../site/lab-records/2026-12-02-irulu-003-ruler.jpg" width="360" alt="Irulu-003 and its wire antenna beside a millimetre ruler."></a>

The raw capture, timing summary and original photos are in the Pi's immutable burn archive. [Irulu-003 flash record](tags.md#irulu-003-dual-network-pilot) · [GitHub Pages lab record](../site/lab-records/2026-12-02-irulu-003-otp.html).

### Try a 3 s offset between two 6 s sets

The CFG-only experiment is to start set 1 normally and put set 2 in **Advertise indefinitely after first trigger**. Give set 2 a VCC high trigger and a 3,000 ms trigger-check period. If the first qualifying check occurs 3 s after set 1 begins, this starts two 6 s trains about 3 s apart while the chip stays enabled. The check period sets sampling cadence. The first check's time relative to the first advert is a hardware measurement. If the chip shuts down before the check, it can send set 1 alone at the next start. Once set 2 starts, the indefinite mode continues at the interval without requiring another high reading. A timer or microcontroller feeding a per-set GPIO trigger is the option for a deliberate phase reference on a continuously powered board. [InPlay Config Tool User Guide, advertising mode](https://www.manualslib.com/manual/3441367/Inplay-Nanobeacon-In100.html?page=28), [InPlay high-trigger example](https://inplay.squarespace.com/blog/nanobeacon-ble-scanner-tutorial-part-1).

```sh
python3 tools/in100_stagger_probe.py /tmp/in100-6s-control.cfg
python3 tools/in100_stagger_probe.py /tmp/in100-6s-gated.cfg --voltage-gate
```

The probes use two synthetic manufacturer fields on channel 37, both at 6 s with random delay disabled. The gated file adds `t2High` only to set 2, using about 1.91 V as a bench threshold. The installed Config Tool compiler packed both and encoded the 3 s check separately from the 6 s advert interval. Use a regulated supply up to 3.0 V with matching UART logic levels for this VCC-monitoring test. Capture markers `60` and `61` from Run in RAM and repeat across several loads. Compare the first-marker offset and whether the subsequent offsets stay near 3 s. For battery-free deployment, prioritize the [Hagalu charge budget and test](pi-bench.md#dual-network-startup-budget) before trying the trigger on solar. [IN100 datasheet, §4.4.1](https://www.inplay-tech.com/IN100_datasheet.pdf#page=23).

## Count activity with a ball switch

**GPIO Edge Count** counts rising transitions on a configured input, including in deep sleep. The hardware count is 24-bit. The payload width just controls how many bytes are sent. InPlay specifies high and low periods longer than 1 ms. Give the input a defined pull, and check contact bounce if one mechanical movement should count as one event. The example uses GPIO2 with a pull-down so a switch closure to VDD makes the rising edge. On the v8.3 Hagalu and Irulu boards, GPIO2 is unconnected at U1 pad 10 and is absent from the programming tail. [InPlay Config Tool User Guide, §2.3](https://dfimg.dfrobot.com/nobody/wiki/5d9b79a87f78ef9c0fe3c98077f89809.pdf#page=36), [Hagalu PCB](../hagalu/insect_tag_v8_solar.kicad_pcb), [Irulu PCB](../irulu/insect_tag_v8_battery.kicad_pcb).

Set GPIO2 to input in `gpio[]` with `"digital": "ie"`, `"pu-pd": 2` and `"latch": 1`. Then enable the edge counter and leave the automatic clear flags off for accumulation across adverts and sleep.

```json
"edgeCount": {
  "enable": 1,
  "srcPin": 2,
  "countEdge": 1,
  "clearByTx": 0,
  "clearBySleep": 0,
  "clearByEvent": 0
}
```

| Payload token | Compiler descriptor | What the compiler requests |
| --- | --- | --- |
| `<EDGE 3byte 0 0>` | `1d 03` | Full GPIO count in little-endian order |
| `<EDGE 3byte 1 0>` | `3d 03` | Full GPIO count in big-endian order |
| `<EDGE 1byte 0 0>` | `1d 01` | One byte with the little-endian flag |
| `<EDGE 1byte 1 0>` | `3d 01` | One byte with the big-endian flag |

The `EDGE` descriptors expose no source address or byte offset. The one-byte variants leave the descriptor's MSB/LSB selector at zero. The big-endian variant still needs a BLE check to determine which byte the chip emits. The compiler's writes to `0x32EC` and `0x0B40` configure the feature and do not establish the address of the live count. If InPlay supplies the address, test a one-byte read at the base plus two for a little-endian count. The vendor's register copy engine offers a fallback through SRAM if an unaligned direct read fails. [InPlay cached-data note](https://github.com/NanoBeacon/config-files/tree/main/Store%20Cached%20Data).

The top byte is `count >> 16`. It stays at zero for 65,535 edges and first changes at edge 65,536. It spans the full 24-bit range in coarse steps, and the count loses continuity when Hagalu loses power. If the receiver sees a verified low-byte field on the same boot with fewer than 256 edges between observations, it can recover the increment as `(new_byte - old_byte) & 0xff`. Use the full count when those assumptions are too restrictive.

### Fit the full activity count into Hubble

Keep the Find My payload unchanged. In the repo's Hubble sensor payload, shorten the diagnostic advertising count from four bytes to two and append the encrypted three-byte switch count just before the authentication tag. This keeps VCC and temperature and makes a **31-byte advert**. Change the raw service-data AD length from `19` to `1a` and the enclosing payload `len` from `30` to `31`.

```json
{"len": 31, "type": 254, "data": "0303a6fc1a16a6fc08<SALT 2byte 0 0><EID 8byte 1 0><VCC 1byte 0 1><TEMP 2byte 0 1><ADVCNT 2byte 0 1><EDGE 3byte 0 1><TAG 4byte 0 0>"}
```

Apply the change to the Hubble set in the combined CFG and enable the GPIO counter globally as above. The eight decrypted bytes are VCC (1), temperature (2), advertising count (2), and switch count (3), all little-endian. The existing `hubble_decode.py` prints the authenticated plaintext hex for this layout. Its automatic sensor formatting expects the original seven-byte layout. The shorter reporting field leaves the separate Hubble EID rotation settings intact.

### Try a button in RAM

Use a cell-free, continuously powered board, a normally-open momentary switch or two insulated leads, and a phone running a BLE scanner. For a 1.55 V Irulu test, power the tag from a regulated 1.55 V supply. Use a UART with verified 1.55 V logic or a level translator between the adapter and tag. Connect adapter TX to tag R, adapter RX to T, and the grounds together. Power the tag from the bench supply alone. [Irulu flex test notes](../flex100/irulu/README.md) · [Programming tail and RAM startup](programming.md)

| Board | Connect the dry contact | Generator option |
|---|---|---|
| Fabricated Irulu v8.3 pilot | GPIO2 ends at U1 pad 10. Reaching it requires fine QFN rework. With a verified lead on GPIO2, connect local VCC through the button and an optional 1 kΩ series resistor to that lead. The programming tail exposes only power and UART. | `--gpio-edge` enables the internal pull-down |
| Irulu 337 flex with R2, R3 and C3 fitted | Substitute the button for SW1 between pad 1 (VCC) and pad 2 (SW_RAW). For an unambiguous count, isolate SW1 or confirm it stays open. The G2 / TP1 dot on the removable head lets you observe the conditioned GPIO2 signal. | `--irulu-motion` uses the board’s pull-down |
| InPlay IN1BN-DKC0-100-C0 development kit | Plug the button or jumper between J4 pin 6 (VBAT) and pin 4 (GPIO2). The fitted K1 button resets the chip. | `--gpio-edge` |

[Irulu v8.3 GPIO2 pad](../irulu/insect_tag_v8_battery.kicad_pcb) · [Flex switch and RC network](../flex100/irulu/README.md) · [InPlay development kit, J4 pinout](https://media.digikey.com/pdf/Data%20Sheets/InPlay%20PDFs/IN100_Dev_Kit.pdf#page=8)

```sh
python3 tools/in100_msb_probe.py /tmp/irulu-button.cfg --gpio-edge
python3 tools/in100_msb_probe.py /tmp/irulu-flex-button.cfg --irulu-motion
```

1. Load the CFG for the board, power up, then select **Probe → Connect → Run in RAM**. Keep the tag powered. In nRF Connect, scan for manufacturer **0xFFFF** and note a stable baseline. Both fixtures advertise approximately every three seconds with all automatic counter clears disabled.
2. With the input initially low, close the contact for about half a second, release for half a second, and leave it open while you read the next packet. A short insulated lead touched to local VCC works the same way. A mechanical switch can bounce and produce multiple accepted edges. InPlay specifies more than 1 ms at each logic level. [Config Tool Guide, §2.3](https://inplay-tech.com/api/storage/public-objects/downloads/manuals/2026-10/NanoBeacon_IN100_Config_Tool_User_Guide_EN.pdf#page=37)
3. Read the three bytes following the marker (`5b` for the bare input, `5c` for the flex). In order they are low, middle, high. Starting from zero, one accepted edge gives `01 00 00`, 255 gives `ff 00 00`, and 256 gives `00 01 00`. The `5b` fixture appends two experimental one-byte fields after the reference.
4. To exercise the middle byte quickly on a bare input, use 256 clean pulses at 100 Hz with 50% duty, common ground and a 0-to-VCC amplitude. This takes 2.56 seconds. Check the native BLE reference after the burst. On the populated flex, apply the pulse at the switch contacts and allow at least 25 ms open for the RC network. [Flex bench procedure](flex-sensing.md#verify-on-the-bench)

### Verify the one-byte field on the bench

```sh
python3 tools/in100_msb_probe.py /tmp/in100-gpio-edge.cfg --gpio-edge
```

Load the key-free fixture in RAM on a bench board with GPIO2 available. Feed a shared-ground square wave from 0 to the chip supply voltage. At 400 Hz with 50% duty, both levels last 1.25 ms and 65,536 edges take about 164 seconds. Keep the chip powered throughout and capture its adverts locally. After manufacturer data marker `5b`, compare the three-byte little-endian reference with the two one-byte fields. Near `0x00FFFF → 0x010000`, the high byte rises from `00` to `01`; the low byte rolls from `ff` to `00`. The current evidence is from the compiler. This capture would establish the hardware behavior.
