#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Send a held reading through three IN100 Find My status bytes, one identity per byte."""

import argparse
import base64
import json
import os
from datetime import datetime
from pathlib import Path

from new_findmy_tag import TEMPLATE, findmy_status_payload


def public_key(path):
    # The tag needs only the advertisement key. Never echo lines from a key file.
    with path.open(encoding="utf-8") as fh:
        matches = [line.split(":", 1)[1].strip() for line in fh
                   if line.startswith("Advertisement key:")]
    if len(matches) != 1:
        raise ValueError(f"{path.name} must contain one Advertisement key line")
    key = base64.b64decode(matches[0], validate=True)
    if len(key) != 28:
        raise ValueError(f"{path.name} must contain a 28-byte advertisement key")
    return key


def counter_snapshot(cfg):
    # The S-35770 returns CNT23..CNT0 in a single read, most significant byte first.
    cfg["i2c"] = {
        "coldBootEn": 1, "warmBootEn": 0, "sw0PwrCtl": 0,
        "sclPin": 5, "sdaPin": 7, "addrBit": 7, "speed": 100, "slvAddr": 0x32,
        "memStoreOffset": 0, "memStoreLen": 3,
        "cmd": ["i2c rx: 0", "i2c rx: 0", "i2c rx: 0", "i2c null:"],
    }
    return [f"<I2C1R{offset} 1byte 0 0>" for offset in range(3)]


def temperature_snapshot(cfg):
    # Request an actual temperature conversion on a room-temperature bench.
    cfg["globalTrigSetting"] = {
        "trig1Src": "vcc", "trig2Src": "temp", "trig3Src": "ch0", "trig4Src": "ch1",
        "trig1Low": 0, "trig2Low": 0, "trig2High": 0,
        "trig3Low": 0, "trig3High": 0, "trig4Low": 0, "trig4High": 0,
        "triggerEn": [0, 1, 0, 0],
    }
    cfg["advSet"][0].update(advModeTrigEn=1, sensorTrigerSrc=["t2High"],
                            postTrigCtrlMode=0, postTrigNumAdv=0, trigCheckPeriod=1000)
    cfg["regSettingCust"] = [
        "write: 0 9 3 14c4 2f80073c",  # Before the first sleep, copy TEMP into SRAM.
        "write: 0 9 0 14c0 11",
    ]


def build(keys, tokens, cfg, ready_event):
    base, = cfg["advSet"]
    company_id = "4c00"
    if ready_event is not None:
        # Arm the Apple company ID on acquisition, publish it only after the
        # first sleep. Cold packets and an unarmed warm wake use the bench ID.
        company_id = "<REG2f84 2byte 0 0>"
        cfg["regSettingCust"].extend([
            "write: 0 1 3 2f84 ffff", "write: 0 1 3 2f88 ffff",
            f"write: 0 {ready_event} 1 2f88 4c",
            "write: 1 1 3 14c4 2f842f88", "write: 1 1 0 14c0 11",
        ])
    sets = []
    for index, (key, token) in enumerate(zip(keys, tokens)):
        address, payload = findmy_status_payload(key, token, company_id=company_id)
        sets.append(dict(base, id=index, bdAddr=address, payload=[payload]))
    if len({item["bdAddr"] for item in sets}) != 3:
        raise ValueError("supply three identities with distinct Bluetooth addresses")
    cfg["advSet"] = sets


def instant(text):
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        raise ValueError("each timestamp must be an ISO 8601 date and time with a UTC offset") from None
    if stamp.utcoffset() is None:
        raise ValueError("each timestamp needs an explicit UTC offset or Z")
    return stamp


def report_bytes(path, devices, start, end):
    if start >= end:
        raise ValueError("--end must be later than --start")
    if len(set(devices)) != 3 or not all(device.strip() for device in devices):
        raise ValueError("supply three distinct, nonempty Gantumoote device IDs")
    with path.open(encoding="utf-8") as fh:
        batch = json.load(fh)
    if not isinstance(batch, dict) or batch.get("ok") is not True or not isinstance(batch.get("devices"), dict):
        raise ValueError("expected a successful dashboard.apple fetch batch with a devices object")

    lanes = []
    for role, device in zip(("high", "middle", "low"), devices):
        rows = batch["devices"].get(device)
        if not isinstance(rows, list):
            raise ValueError(f"missing or invalid report list for {role}")
        values = set()
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"invalid report for {role}")
            timestamp = instant(row.get("timestamp"))
            if start <= timestamp < end:
                value = row.get("status")
                if value is None:
                    continue
                if type(value) is not int or not 0 <= value <= 255:
                    raise ValueError(f"invalid {role} status in the window (expected an integer in 0..255)")
                values.add(value)
        if len(values) > 1:
            raise ValueError(f"conflicting {role} statuses in the window")
        if not values:
            raise ValueError(f"no {role} status in the window")
        lanes.append(values.pop())
    return bytes(lanes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make", help="write one three-set CFG")
    make.add_argument("output", type=Path)
    make.add_argument("--keys", type=Path, nargs=3, required=True, metavar=("HIGH", "MIDDLE", "LOW"),
                      help="three existing Find My .keys files, in byte order")
    source = make.add_mutually_exclusive_group(required=True)
    source.add_argument("--word", type=lambda s: int(s, 0), help="known 24-bit SRAM test word")
    source.add_argument("--temperature", action="store_true", help="held on-chip temperature register")
    source.add_argument("--s35770", action="store_true", help="held external S-35770 rising-edge count")
    decode = commands.add_parser("decode", help="join the three statuses of one held sample")
    reports = commands.add_parser("reports", help="join raw statuses from a saved dashboard.apple fetch batch",
                                  description="Use a window known to contain one uninterrupted powered run "
                                              "with one held sample. Report times cannot establish that condition.")
    reports.add_argument("batch", type=Path)
    for role in ("high", "middle", "low"):
        decode.add_argument("--" + role, type=lambda s: int(s, 0), required=True)
        reports.add_argument("--" + role, required=True, metavar="DEVICE_ID")
    reports.add_argument("--start", required=True, help="inclusive observation time with UTC offset or Z")
    reports.add_argument("--end", required=True, help="exclusive observation time with UTC offset or Z")
    args = parser.parse_args()
    if args.command == "decode":
        try:
            lanes = bytes((args.high, args.middle, args.low))
        except ValueError:
            parser.error("each status must be in 0..255")
    elif args.command == "reports":
        try:
            lanes = report_bytes(args.batch, (args.high, args.middle, args.low),
                                 instant(args.start), instant(args.end))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    if args.command in ("decode", "reports"):
        print(f"0x{lanes.hex().upper()}  ({int.from_bytes(lanes, 'big')})")
        return

    if args.output.suffix.lower() != ".cfg":
        parser.error("output must end in .cfg")
    cfg = json.loads(Path(TEMPLATE).read_bytes())
    cfg["r2Overlay"] = 7  # Three static Find My identities use no on-chip AES key slots.
    tokens = [f"<REG{0x2f80 + offset:x} 1byte 0 0>" for offset in (2, 1, 0)]
    ready_event = None
    if args.word is not None:
        if not 0 <= args.word <= 0xffffff:
            parser.error("--word must be in 0..0xffffff")
        cfg["regSettingCust"] = [f"write: 3 1 3 2f80 {args.word:08x}"]
    elif args.temperature:
        temperature_snapshot(cfg)
        ready_event = 8  # TX done after the temperature trigger qualified.
    else:
        tokens = counter_snapshot(cfg)
        ready_event = 5  # I2C operation done.

    try:
        build([public_key(path) for path in args.keys], tokens, cfg, ready_event)
        data = json.dumps(cfg, indent=2) + "\n"
        with os.fdopen(os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as fh:
            fh.write(data)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Wrote {args.output}. Set 1 = HIGH, set 2 = MIDDLE, set 3 = LOW.")


if __name__ == "__main__":
    main()
