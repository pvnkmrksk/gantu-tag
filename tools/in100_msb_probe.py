#!/usr/bin/env python3
"""Write a key-free IN100 RAM diagnostic for SRAM, GPIO edges or a Hagalu photodiode."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new .cfg file")
    probe = parser.add_mutually_exclusive_group()
    probe.add_argument("--value", type=lambda value: int(value, 0),
                       help="unsigned 16-bit SRAM word (default: 0x1234)")
    probe.add_argument("--word24", type=lambda value: int(value, 0),
                       help="write a 24-bit value to SRAM and advertise it whole and as three independent bytes")
    probe.add_argument("--gpio-edge", action="store_true",
                       help="compare full and one-byte rising edge counts on GPIO2")
    probe.add_argument("--irulu-motion", action="store_true",
                       help="advertise the full GPIO2 count from Irulu's passive switch and RC input with internal pulls disabled")
    probe.add_argument("--compare-qdec", action="store_true",
                       help="compare native GPIO2 edges with the separate one-pin quadrature decoder in RAM")
    probe.add_argument("--hagalu-light", action="store_true",
                       help="advertise ADC CH1 from the external photodiode on Hagalu's A1/TP2 tail contact")
    args = parser.parse_args()
    value = 0x1234 if args.value is None else args.value
    if not 0 <= value <= 0xFFFF:
        parser.error("--value must be between 0 and 0xffff")
    if args.word24 is not None and not 0 <= args.word24 <= 0xffffff:
        parser.error("--word24 must be between 0 and 0xffffff")
    if args.output.suffix.lower() != ".cfg":
        parser.error("output must end in .cfg")

    template = Path(__file__).resolve().parents[1] / "configs" / "findmy-template.cfg"
    cfg = json.loads(template.read_bytes())
    adv, = cfg["advSet"]
    cfg["regSetting"] = []
    cfg["guiRuntimeCfg"] = "tx_interval_max=30000;"
    if args.hagalu_light:
        cfg["regSettingCust"] = []
        mgpio5 = next(pin for pin in cfg["gpio"] if pin["id"] == 5)
        # The GUI's Analog selection is serialized as digital="disable".
        mgpio5.update({"digital": "disable", "pu-pd": 0, "latch": 0})
        ch1 = next(channel for channel in cfg["adc"] if channel["ch"] == 1)
        # Config Tool channel defaults, passive sensor, native 0.8 V/1024 count units.
        ch1.update({"enable": 1, "vddCtrlEn": 0, "gndCtrlEn": 0, "skipSample": 2,
                    "avgSample": 16, "sampleInterval": 4, "delayStart": 4, "delaySample": 13,
                    "unitLsb": 0.00078125, "valueV14": 1.4, "valueV04": 0.4})
        adv["payload"] = [{"len": 6, "type": 255, "data": "ffff5d<ADC CH1 2byte 0 0>"}]
    elif args.gpio_edge or args.irulu_motion or args.compare_qdec:
        cfg["regSettingCust"] = []
        cfg["edgeCount"] = {
            "enable": 1, "srcPin": 2, "countEdge": 1,
            "clearByTx": 0, "clearBySleep": 0, "clearByEvent": 0,
        }
        gpio2 = next(pin for pin in cfg["gpio"] if pin["id"] == 2)
        gpio2.update({"digital": "ie", "pu-pd": 2 if args.gpio_edge else 0, "latch": 1})
        if args.compare_qdec:
            cfg["qdec"].update({"enable": 1, "runGpioEdgeDetect": 1, "clearCount": 0,
                                "endCode": 0, "twoStep": 0, "gpio": [2], "code": [0, 1]})
            adv["payload"] = [{
                "len": 10, "type": 255,
                "data": "ffff5f<EDGE 3byte 0 0><QDEC 2byte 0 0><REG1381 1byte 0 0>",
            }]
        elif args.irulu_motion:
            adv["payload"] = [{"len": 7, "type": 255, "data": "ffff5c<EDGE 3byte 0 0>"}]
        else:
            adv["payload"] = [{
                "len": 9, "type": 255,
                "data": "ffff5b<EDGE 3byte 0 0><EDGE 1byte 0 0><EDGE 1byte 1 0>",
            }]
    elif args.word24 is not None:
        cfg["regSettingCust"] = [f"write: 3 1 3 2f80 {args.word24:08x}"]
        adv["payload"] = [{
            "len": 10, "type": 255,
            "data": (
                "ffff5e<REG2f80 3byte 0 0>"
                "<REG2f82 1byte 0 0><REG2f81 1byte 0 0><REG2f80 1byte 0 0>"
            ),
        }]
    else:
        cfg["regSettingCust"] = [f"write: 3 1 3 2f80 {value:08x}"]
        adv["payload"] = [{
            "len": 10,
            "type": 255,
            "data": (
                "ffff5a"
                "<REG2f80 2byte 0 0><REG2f80 2byte 1 0>"
                "<REG2f80 1byte 0 0><REG2f81 1byte 0 0>"
            ),
        }]

    try:
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(cfg, output, indent=2)
            output.write("\n")
    except FileExistsError:
        parser.error(f"output already exists: {args.output}")

    if args.hagalu_light:
        print("Manufacturer AD structure: 06 ff ff ff 5d <ADC CH1 raw code LE, 2 B>")
    elif args.compare_qdec:
        print("Manufacturer AD: 0a ff ff ff 5f <GPIO2 count LE, 3 B> <QDEC LE, 2 B> <REG1381, 1 B>")
    elif args.irulu_motion:
        print("Manufacturer AD structure: 07 ff ff ff 5c <rising-edge count LE, 3 B>")
    elif args.gpio_edge:
        print("Manufacturer AD structure: 09 ff ff ff 5b <count LE, 3 B> <LE, 1 B> <BE, 1 B>")
    elif args.word24 is not None:
        whole = args.word24.to_bytes(3, "little")
        expected = bytes.fromhex("0a ff ff ff 5e") + whole + whole[::-1]
        print(f"Expected manufacturer AD structure: {expected.hex(' ')}")
    else:
        low, high = value.to_bytes(2, "little")
        manufacturer_data = bytes((0xFF, 0xFF, 0x5A, low, high, high, low, low, high))
        print(f"Expected manufacturer AD structure: 0a ff {manufacturer_data.hex(' ')}")


if __name__ == "__main__":
    main()
