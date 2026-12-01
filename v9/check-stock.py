#!/usr/bin/env python3
"""Check JLC assembly stock against the populated footprints in the three flex boards."""

import argparse
import csv
import io
import json
import re
import sys
import time
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
ORDER = ROOT / "order" / "insect_tag_v8.3_jlc_order.zip"
DETAIL = "https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode="
SEARCH = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"
PILOT_U2 = "C2066667"
SOT_U2 = "C544505"
SUPERVISORS = {
    SOT_U2: "earlier SOT-23 layout",
    PILOT_U2: "selected original X2SON",
    "C2871539": "same chip, 250-piece reel",
    "C2066603": "TPS3839, existing DQN footprint",
    "C1880331": "TPS3839, existing DQN footprint",
    "C2067516": "same SOT-23, short reel",
}
CAP_TEST = "C77003"
SWITCH_TEST = "C42371121"
MOTION_CODES = {
    SWITCH_TEST: "Hanxia omnidirectional contact",
    "C2676220": "TI Schmitt buffer, YFP four-ball",
    "C142017": "330 kΩ motion pulldown",
    "C274342": "220 Ω contact inrush limiter",
    "C48986290": "22 nF motion timing capacitor",
    "C2677751": "TI positive-edge D flip-flop, YFP eight-ball",
    "C274346": "150 kΩ reset timer",
    "C76928": "100 nF timing and local bypass",
    "C295786": "1 MΩ CHIP_EN",
    "C2666930": "ABLIC S-35770 industrial event counter",
    "C29152510": "ABLIC S-35770 event counter, alternate part",
    "C2675496": "TI SN74LV8154 dual counter, 2 V+ prototype",
    "C2652295": "NXP PCA9555A I²C expander, 2 V+ prototype",
    "C6228905": "Renesas SLG47512V · 1.6 × 1.6 mm GreenPAK",
    "C509078": "Renesas DA14531 · 2.0 × 1.7 mm WLCSP",
    "C509077": "Renesas DA14531 · 2.2 × 3.0 mm QFN",
    "C3021082": "QST QMI8658A motion sensor",
    "C17643415": "ADXL367 MEMS, reel",
    "C7424127": "ADXL367 MEMS, alternate packing",
    "C2844282": "SQ-MIN-200 contact",
    "C9900317213": "MVS0608.02 contact",
}


def flex_units():
    """Read top-level footprint fields from native KiCad 10 board text; skip explicit BOM exclusions."""
    boards = ("hagalu-fold/hagalu_fold", "hagalu-straight/hagalu_straight", "irulu/irulu_337_flex")
    units, labels = [], {}
    for board in boards:
        source = (ROOT / "flex100" / (board + ".kicad_pcb")).read_text()
        footprints = re.findall(r'^\t\(footprint .*?^\t\)$', source, re.M | re.S)
        if not footprints or len(footprints) != len(re.findall(r'^\t\(footprint ', source, re.M)):
            raise ValueError(f"unable to read every native footprint from {board}")
        unit = {}
        for footprint in footprints:
            attributes = re.search(r'^\t\t\(attr ([^\n)]+)\)', footprint, re.M)
            if attributes and {"exclude_from_bom", "dnp"}.intersection(attributes[1].split()):
                continue
            fields = dict(re.findall(r'^\t\t\(property "(Reference|Value|LCSC)" "([^"]*)"', footprint, re.M))
            ref, code = fields["Reference"], fields.get("LCSC", "")
            if ref in unit or not re.fullmatch(r"C\d+", code):
                raise ValueError(f"{board}: duplicate reference or missing assembly code for {ref}")
            unit[ref], labels[code] = code, fields["Value"]
        units.append(unit)
    if units[0] != units[1] or any(u.get("U2") not in (PILOT_U2, SOT_U2) for u in units[:2]):
        raise ValueError("Hagalu board populations or selected supervisor differ")
    return units, labels


def read_units():
    """Require all like-marked tags in the as-ordered BOM to agree."""
    variants = defaultdict(lambda: defaultdict(dict))
    labels = {}
    with zipfile.ZipFile(ORDER) as archive:
        with archive.open("insect_tag_v8_combined_panel_bom.csv") as bom:
            for row in csv.DictReader(io.TextIOWrapper(bom, encoding="utf-8-sig")):
                code = row["LCSC"]
                labels[code] = row["Comment"]
                for designator in row["Designator"].split(","):
                    ref, variant, copy = designator.strip().rsplit("_", 2)
                    if ref in variants[variant][copy]:
                        raise ValueError(f"duplicate designator {designator}")
                    variants[variant][copy][ref] = code
    result = {}
    for variant in ("S6", "V1"):
        copies = list(variants[variant].values())
        if not copies or not all(unit == copies[0] for unit in copies):
            raise ValueError(f"missing or inconsistent {variant} populations in order archive")
        result[variant] = copies[0]
    if result["S6"]["U2"] != PILOT_U2:
        raise ValueError("pilot supervisor differs from comparison parts")
    return result, labels


def request_part(code):
    request = Request(DETAIL + code, headers={"User-Agent": "GantuTagStock/1.0"})
    with urlopen(request, timeout=20) as response:
        record = json.load(response)
        if str(record.get("code")) == "429":
            raise HTTPError(request.full_url, 429, "rate limited", response.headers, None)
    part = record.get("data") or {}
    if record.get("code") != 200 or part.get("componentCode") != code:
        raise ValueError(f"{code}: missing or mismatched JLC record")
    if part.get("componentStatus") != "yes" or type(part.get("stockCount")) is not int:
        raise ValueError(f"{code}: unavailable or unknown JLC stock")
    for field in ("stockCount", "leastPatchNumber", "lossNumber"):
        if type(part.get(field)) is not int or part[field] < 0:
            raise ValueError(f"{code}: invalid JLC field {field}")
    return part


def retry_delay(error):
    header = (error.headers or {}).get("Retry-After", "5")
    if header.isdecimal():
        return int(header)
    try:
        return max(0, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return 5


def part_detail(code):
    for attempt in range(4):
        try:
            return request_part(code)
        except HTTPError as error:
            if error.code != 429 or attempt == 3:
                raise
            delay = max(retry_delay(error), 2 ** attempt)
            if delay > 60:
                raise
            time.sleep(delay)


def scan_parts(parts, candidates):
    """Reuse exact BOM lookups, then check each remaining candidate against public inventory."""
    unknown = {}
    for code in candidates:
        if code in parts:
            continue
        try:
            parts[code] = part_detail(code)
        except HTTPError as error:
            unknown[code] = f"HTTP {error.code}"
            if error.code == 429:
                delay = retry_delay(error)
                if delay > 60:
                    unknown.update({other: "rate limit still active" for other in candidates
                                    if other not in parts and other not in unknown})
                    break
                time.sleep(delay)
        except (OSError, ValueError, KeyError) as error:
            unknown[code] = str(error)

    print("| JLC | Function | Exact MPN | Stock | Min placement | Setup loss |")
    print("|---|---|---|---:|---:|---:|")
    for code, purpose in candidates.items():
        if code in unknown:
            print(f"| {code} | {purpose} | — | unknown ({unknown[code]}) | — | — |")
        else:
            part = parts[code]
            print(f"| {code} | {purpose} | {part['componentModelEn']} | {part['stockCount']:,} | "
                  f"{part['leastPatchNumber']} | {part['lossNumber']} |")
    return not unknown


def plot_motion(path, parts, checked, selection=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import StrMethodFormatter

    labels = selection or {
        SWITCH_TEST: "Hanxia HX-0805-C2 contact",
        "C142017": "R2 · 330 kΩ pulldown",
        "C274342": "R3 · 220 Ω current limiter",
        "C48986290": "C3 · 22 nF timing capacitor",
        "C2666930": "ABLIC S-35770 industrial counter",
        "C17643415": "ADI ADXL367 accelerometer · RL7 reel",
        "C2675496": "TI SN74LV8154 counter · 2 V+ prototype",
        "C2652295": "NXP PCA9555A expander · 2 V+ prototype",
    }
    fig, ax = plt.subplots(figsize=(9.2, 1.5 + 0.49 * len(labels)), layout="constrained")
    values = [parts[code]["stockCount"] for code in labels if code in parts]
    limit = max([1, *values]) * 1.4
    ax.set_xscale("symlog", linthresh=1)
    ax.set_xlim(-0.18, limit)
    ax.set_xticks([tick for tick in (0, 1, 10, 100, 1000, 10000, 100000) if tick <= limit])
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.grid(axis="x", color="#d7dddc", linewidth=.8)
    ax.set_axisbelow(True)
    for y, code in enumerate(labels):
        part = parts.get(code)
        label = "unknown"
        if part is not None:
            count = part["stockCount"]
            label = f"{count:,}"
            ax.hlines(y, 0, count, linewidth=2, color="#93bbb7")
            ax.scatter(count, y, color="#17746e" if count else "#ab4b31", s=52, zorder=3)
        ax.text(1.025, y, label, transform=ax.get_yaxis_transform(), ha="left", va="center",
                fontweight="bold", fontsize=10)
    ax.set_yticks(range(len(labels)), [f"{name}\n{code}" for code, name in labels.items()], fontsize=9)
    ax.set_ylim(len(labels) - .5, -.5)
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    ax.set_xlabel("Public JLCPCB assembly stock (units, logarithmic above 1)")
    ax.set_title(f"Irulu motion parts  ·  {checked:%Y-%m-%d %H:%M UTC}", loc="left", pad=11)
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


def screen_target(part, quantities):
    # These are three prospective PCBA jobs, each with its own feeder setup.
    return sum(max((q * 110 + 99) // 100, q + part["lossNumber"], part["leastPatchNumber"])
               for q in quantities if q)


def scan_supervisors(per_job, target):
    """Include stock for a single form, both jobs, and the planning margin."""
    matching = []
    codes = set()
    covered = Counter()
    page = 1
    while True:
        params = {"secondSortName": "Supervisor and Reset ICs", "firstSortName": "Power Management (PMIC)",
                  "secondSortId": 3202, "startStockNumber": per_job, "stockFlag": True,
                  "currentPage": page, "pageSize": 700}
        query = Request(SEARCH, data=json.dumps(params).encode(),
                        headers={"Content-Type": "application/json", "User-Agent": "GantuTagStock/1.0"})
        with urlopen(query, timeout=45) as response:
            result = json.load(response)
        if result["code"] != 200:
            raise ValueError(f"JLC supervisor search failed on page {page}")
        info = result["data"]["componentPageInfo"]
        for part in info["list"] or []:
            code = part["componentCode"]
            stock = part["stockCount"]
            if code in codes or stock < per_job or part["componentTypeEn"] != params["secondSortName"]:
                raise ValueError("JLC supervisor results changed during pagination or filters were ignored")
            codes.add(code)
            if stock >= 2 * per_job:
                covered["nominal"] += 1
            if stock >= target:
                covered["planning"] += 1
            attrs = {a["attribute_name_en"]: a["attribute_value_name"] for a in part["attributes"] or []}
            trips = re.findall(r"(\d+(?:\.\d+)?)\s*(m?V)", attrs.get("Threshold Voltage") or "")
            low_trip = any(1.35 <= float(n) / (1000 if unit == "mV" else 1) <= 2.15 for n, unit in trips)
            pilot_lands = re.match(r"TPS383[19].*DQN", part["componentModelEn"])
            if low_trip or pilot_lands or code in {"C2864821", "C135984"}:
                setup = max(per_job + part["lossNumber"], part["leastPatchNumber"])
                matching.append((code, part["componentModelEn"], part["componentSpecificationEn"],
                                 attrs.get("Threshold Voltage"), attrs.get("Output Type"), attrs.get("Quiescent Current"),
                                 attrs.get("Reset Timeout"), stock, setup * 2))
        if page >= info["pages"]:
            break
        page += 1
    if len(codes) != info["total"]:
        raise ValueError("Incomplete supervisor category results")
    print(f"JLC public supervisor category: {len(codes)} records with {per_job}+ units, "
          f"{covered['nominal']} with {2 * per_job}+, {covered['planning']} with {target}+.")
    print("Published fixed trip(s) in the 1.35–2.15 V window, every stocked TPS3831/3839 DQN, and adjustable C2864821/C135984.")
    print("Verify timing and pinout in primary datasheets.")
    print("| Code | Model | Package | Catalog trip(s) | Output | IQ | Catalog delay | Stock | Two jobs incl. JLC setup |")
    print("|---|---|---|---|---|---|---|---:|---:|")
    for row in matching:
        print("| " + " | ".join(str(value) if value is not None else "unspecified" for value in row) + " |")
    comp = part_detail("C220591")
    print(f"\nAdjustable push-pull comparator outside this category: {comp['componentModelEn']} C220591, "
          f"{comp['stockCount']} available, minimum placement {comp['leastPatchNumber']}, setup loss {comp['lossNumber']}.")
    trial_codes = ("C25780", "C26083", "C2871454", "C2871475", "C2867197", "C20345932",
                   "C20345925", "C2876746")
    print("Divider resistors, other compact comparators and the harvester comparison:")
    with ThreadPoolExecutor(max_workers=4) as pool:
        for item in pool.map(part_detail, trial_codes):
            print(f"{item['componentCode']}  {item['componentModelEn']}  {item['stockCount']:,}")
    print("\nSeparate upstream inventory at the TI store, outside JLC assembly stock:")
    for model in ("TPS3831G18DQNR", "TPS3831G18DQNT"):
        with urlopen("https://www.ti.com/storeservices/cart/opninventory?opn=" + model, timeout=20) as response:
            part = json.load(response)
        if part.get("orderable_number") != model or type(part.get("inventory")) is not int:
            raise ValueError(f"TI upstream inventory unavailable for {model}")
        print(f"{model}  {part['inventory']:,}")


def plot_coverage(path, rows, checked):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = {
        SOT_U2: "Hagalu U2 · alternative SOT-23",
        PILOT_U2: "Hagalu U2 · selected original DQN",
        "C2871539": "Hagalu U2 · identical, short reel",
        "C6062024": "IN100 radio",
        "C5203638": "26 MHz crystal",
        "C145328": "Harvesting photodiode",
    }
    for code, label in ((SWITCH_TEST, "Irulu motion contact"), ("C48986290", "Irulu 22 nF timing capacitor")):
        if code in rows:
            names[code] = label
    fig, ax = plt.subplots(figsize=(8, .42 * len(names) + .85), layout="constrained")
    for y, (code, label) in enumerate(names.items()):
        part, quantities = rows[code]
        demand = sum(quantities)
        stock = part["stockCount"]
        ratio = stock / demand
        ax.barh(y, ratio, height=0.55, color="#16736f" if stock >= demand else "#b94830")
        ax.text(ratio * 1.05 + .02, y, f"{stock:,} / {demand:,}", va="center", fontsize=9,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.5})
    ax.set_yticks(range(len(names)), names.values())
    ax.invert_yaxis()
    ax.axvline(1, color="#343a40", linewidth=1, linestyle="--")
    ax.set_xlim(0, max(rows[c][0]["stockCount"] / sum(rows[c][1]) for c in names) * 4)
    ax.set_xscale("symlog", linthresh=1)
    ax.set_xticks([x for x in (0, 1, 3, 10, 30, 100, 300, 1000) if x < ax.get_xlim()[1]])
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:g}"))
    ax.set_xlabel("Public JLC assembly stock ÷ fitted demand    (1 = one batch)")
    ax.set_title(f"Stock for 3 tag variants  ·  {checked:%Y-%m-%d} UTC", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quantity", type=int, default=100, help="assembled tags per form (default 100)")
    parser.add_argument("--test-caps", type=int, default=0, help="470 nF C5 placements per Hagalu form")
    parser.add_argument("--supervisor", choices=("saved", "pilot", "sot", "flex"), default="saved",
                        help="default to saved boards; compare pilot DQN or SOT-23 ('flex' is the prior SOT alias)")
    parser.add_argument("--plot", type=Path, help="write a coverage or motion-only inventory plot (requires matplotlib)")
    parser.add_argument("--scan-supervisors", action="store_true",
                        help="also scan the stocked JLC supervisor category for comparable trips")
    parser.add_argument("--scan-motion", action="store_true",
                        help="also check exact motion parts, support passives and alternate sensors")
    parser.add_argument("--buffered-u2", action="store_true",
                        help="look up the proposed TLV803E, its pull-up and the candidate buffers")
    parser.add_argument("--motion-only", nargs="*", metavar="JLC_CODE",
                        help="check only motion parts, optionally selecting exact JLC codes from the motion list")
    args = parser.parse_args()
    if args.buffered_u2:
        print(f"Buffered Hagalu U2 alternatives, {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}")
        return int(not scan_parts({}, {"C2866117": "TLV803E supervisor", "C2766920": "47 MΩ trial pull-up",
                                      "C2675715": "TI DSF buffer", "C2675707": "TI DPW buffer",
                                      "C545628": "Nexperia GX4 buffer", "C2676220": "TI YFP buffer"}))
    if args.motion_only is not None:
        for code in args.motion_only:
            if code not in MOTION_CODES:
                parser.error(f"{code} is not in the motion parts list")
        selection = {code: MOTION_CODES[code] for code in args.motion_only}
        checked = datetime.now(timezone.utc)
        parts = {}
        print(f"JLC public motion-parts inventory, {checked:%Y-%m-%d %H:%M UTC}")
        complete = scan_parts(parts, selection or MOTION_CODES)
        if args.plot:
            plot_motion(args.plot, parts, checked, selection)
        return 0 if complete else 1
    if args.quantity < 1 or not 0 <= args.test_caps <= args.quantity:
        parser.error("quantity must be positive and test-caps in [0, quantity]")

    read_units()  # Validate the independently archived pilot for the comparison supervisor.
    units, labels = flex_units()
    selected_u2 = {"saved": units[0]["U2"], "pilot": PILOT_U2, "sot": SOT_U2, "flex": SOT_U2}[args.supervisor]
    for unit in units[:2]:
        unit["U2"] = selected_u2
    counts = [Counter(unit.values()) for unit in units]
    demand = {code: [board[code] * args.quantity for board in counts]
              for code in sorted(set().union(*counts))}
    if args.test_caps:
        for index in (0, 1):
            demand[units[index]["C5"]][index] -= args.test_caps
        demand[CAP_TEST] = [args.test_caps, args.test_caps, 0]
    alternate_codes = [code for code in SUPERVISORS if code != selected_u2]
    codes = [*demand, *alternate_codes]
    checked = datetime.now(timezone.utc)
    with ThreadPoolExecutor(max_workers=3) as pool:
        parts = dict(zip(codes, pool.map(part_detail, codes)))

    print(f"JLC public assembly stock, {checked:%Y-%m-%d %H:%M UTC}, {args.quantity} tags per form")
    print("| JLC | Model | Fold | Straight | Irulu | Fitted | Screen target | Stock |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    rows = {}
    short = []
    for code in codes:
        quantities = demand.get(code, demand[selected_u2])
        if code == alternate_codes[0]:
            print("| **Other U2 options (footprints differ)** | | | | | | | |")
        part = parts[code]
        rows[code] = (part, quantities)
        model = part["componentModelEn"]
        description = SUPERVISORS.get(code) or labels.get(code, "470 nF C5 experiment")
        part_label = model if description == model else f"{model} ({description})"
        target = screen_target(part, quantities)
        if code in demand and part["stockCount"] < target:
            short.append(code)
        print(f"| {code} | {part_label} | {' | '.join(map(str, quantities))} | "
              f"{sum(quantities)} | {target} | {part['stockCount']:,} |")
    if args.plot:
        plot_coverage(args.plot, rows, checked)
    if args.scan_supervisors:
        print()
        scan_supervisors(args.quantity, screen_target(parts[selected_u2], demand[selected_u2]))
    if args.scan_motion:
        print("\nSelected motion footprint options and sourcing comparisons")
        if not scan_parts(parts, MOTION_CODES):
            return 1
    if short:
        print("Selected BOM below planning target: " + ", ".join(short), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, URLError, ValueError, KeyError, zipfile.BadZipFile) as error:
        sys.exit(f"Stock check incomplete: {error}")
