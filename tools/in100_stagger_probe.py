#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generate a key-free IN100 RAM probe for the phase of two six-second sets."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new .cfg file")
    parser.add_argument("--voltage-gate", action="store_true",
                        help="start set 2 on a VCC check scheduled every 3 seconds")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".cfg":
        parser.error("output must end in .cfg")

    template = Path(__file__).resolve().parents[1] / "configs" / "findmy-template.cfg"
    cfg = json.loads(template.read_bytes())
    base, = cfg["advSet"]
    cfg["advSet"] = [
        dict(base, id=index, bdAddr=f"c000000000{index + 1:02x}", interval=6000,
             randomDlyType=4, chCtrl=6, payload=[
                 {"len": 4, "type": 255, "data": f"ffff{0x60 + index:02x}"},
             ])
        for index in range(2)
    ]
    cfg["regSettingCust"] = []

    if args.voltage_gate:
        # 61 ticks at the template's 31.25 mV per tick is about 1.91 V.
        cfg["globalTrigSetting"] = {
            "trig1Src": "vcc", "trig2Src": "vcc", "trig3Src": "ch0", "trig4Src": "ch1",
            "trig1Low": 0, "trig2Low": 0, "trig2High": 61,
            "trig3Low": 0, "trig3High": 0, "trig4Low": 0, "trig4High": 0,
            "triggerEn": [0, 1, 0, 0],
        }
        cfg["advSet"][1].update(
            advModeTrigEn=1, sensorTrigerSrc=["t2High"],
            postTrigCtrlMode=0, postTrigNumAdv=0, trigCheckPeriod=3000,
        )

    try:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(cfg, output, indent=2)
            output.write("\n")
    except FileExistsError:
        parser.error(f"output already exists: {args.output}")

    print("Both sets use channel 37 and a 6 s interval without random delay.")
    if args.voltage_gate:
        print("Set 2 starts on the first high VCC trigger. Measure the first check's offset.")
    print("Watch manufacturer ID ffff, markers 60 (set 1) and 61 (set 2).")


if __name__ == "__main__":
    main()
