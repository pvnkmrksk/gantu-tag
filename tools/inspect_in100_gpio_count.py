#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inspect the installed InPlay macOS compiler's native GPIO-count selectors, offline."""

import argparse
import dis
import marshal
from pathlib import Path
import sys
from types import CodeType
from unittest.mock import patch
import zlib

from check_in100_findmy_bytes import APP, CheckError, CompilerModules


C0_BUNDLE = Path("/Applications/NanoBeaconConfigTool/IN120Tools/IN120ConfigTool.app/Contents/MacOS/IN120ConfigTool")


def inspect_selectors():
    from beacon.advset import AdvSet
    from beacon.beacon_efuse_format import packetF1to7
    from beacon.beacon_packet_format import packetCtlTable
    from beacon.mem_trigger_storage import MemTriggerStorage

    cases = {
        "EDGE 3byte 0 0": "1d 03",
        "EDGE 3byte 1 0": "3d 03",
        "EDGE 2byte 0 0": "1d 02",
        "EDGE 1byte 0 0": "1d 01",
        "EDGE 1byte 1 0": "3d 01",
        "SPST-EDGE 1byte 0 0": "1d 01",
        "GPIO 1byte 0 0": "1b 04",
        "AON-GPIO 1byte 0 0": "1b 05",
        "QDEC 2byte 0 0": "1f 02 80 13",
        "REG1381 1byte 0 0": "1f 01 81 13",
        "I2C1R1 1byte 0 0": "1f 01 01 23",
    }
    print("IN100 synthetic field                 Packed descriptor")
    for token, expected in cases.items():
        adv = AdvSet(0)
        adv.payload = [f"<{token}>"]
        table = packetCtlTable()
        adv.add_payload_to_packet_ctl_tab(table, MemTriggerStorage())
        field, = table.f1to7
        packed = packetF1to7()
        for name in vars(packed).keys() & vars(field).keys():
            setattr(packed, name, getattr(field, name))
        descriptor = bytes(packed.toByteArray()).hex(" ")
        print(f"<{token}>{' ' * (34 - len(token))}{descriptor}")
        if descriptor != expected:
            raise CheckError(f"descriptor differs for <{token}>; check this compiler revision")


def inspect_quadrature():
    from beacon import adv_dynamic_data
    from beacon.beacon import Beacon

    # The compiler constructs a QDEC field definition, then omits it from the picker.
    # Capture that definition while running the unmodified catalog builder.
    items = {}
    item_type = adv_dynamic_data.DynamicDataItem

    def record_item(name, tag):
        items[tag] = item_type(name, tag)
        return items[tag]

    with patch.object(adv_dynamic_data, "DynamicDataItem", record_item):
        catalog = adv_dynamic_data.DynamicData()
        catalog.setup_data()
    qdec = items["QDEC"]
    if (qdec.fixed_len, qdec.len, qdec.max_len) != (True, 2, 2) or qdec in catalog.datas:
        raise CheckError("QDEC field definition differs; check this compiler revision")
    print("\nThe compiler defines the QDEC result as two bytes and omits it from its field picker.")
    for pins, codes in (([2], [0, 1]), ([2, 3], [0, 1, 3, 2])):
        beacon = Beacon()
        beacon.qdec.load_config({"qdec": {"enable": 1, "runGpioEdgeDetect": 1, "clearCount": 0,
                                          "endCode": 0, "twoStep": 0, "interval": 999, "timeout": 1999,
                                          "gpio": pins, "code": codes}})
        packet = beacon.convert_to_packet(False, True)
        configured = {r.addr for r in packet.region2.regSettingArray}
        if not packet.region1.plsdtct_en or not {0x1360, 0x1364, 0x1368} <= configured:
            raise CheckError("QDEC configuration failed to encode")
        print(f"GPIO {pins}, state sequence {codes}: host emitted QDEC control, pin map and state table.")
    print("Encoding these settings does not establish how the C1 silicon counts these signals.")


def method(archive, module, classname, name):
    _, start, size = archive.entries[module]
    code = marshal.loads(zlib.decompress(archive.archive[start:start + size]))
    for component in (classname, name):
        code, = [obj for obj in code.co_consts if isinstance(obj, CodeType) and obj.co_name == component]
    return code


def inspect_registers(archive, module, classname, name, *addresses):
    code = method(archive, module, classname, name)
    if not set(addresses) <= set(v for v in code.co_consts if type(v) is int):
        raise CheckError(f"register constants differ in {classname}.{name}; check this compiler revision")
    print(f"{classname}.{name:<24} " + ", ".join(f"0x{addr:04X}" for addr in addresses))


def inspect_debug_window(archive):
    code = method(archive, "gui.uis.wrapper.debug_widget", "DebugWidget", "register_read")
    ops = [(i.opname, i.argrepr) for i in dis.get_instructions(code)]
    upper_check = [("LOAD_FAST", "address"), ("LOAD_CONST", "16384"), ("COMPARE_OP", ">")]
    if not any(ops[i:i + len(upper_check)] == upper_check for i in range(len(ops))):
        raise CheckError("register-read address check differs in this GUI revision")
    print("DebugWidget.register_read rejects addresses greater than 0x4000.\n"
          "0x0000 through 0x3FFF contain 4,096 aligned word starts. The UI also accepts "
          "the boundary value 0x4000. Implemented registers are chip-specific.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Run with the app's Python bytecode version (currently 3.12).")
    parser.add_argument("--compiler", type=Path, default=APP, help="standalone IN100ConfigTool executable")
    parser.add_argument("--c0-bundle", type=Path, default=C0_BUNDLE,
                        help="IN120ConfigTool executable containing the separate IN100C0 compatibility module")
    args = parser.parse_args()
    standalone = CompilerModules(args.compiler)
    sys.meta_path.insert(0, standalone)
    try:
        inspect_selectors()
        inspect_quadrature()
    finally:
        sys.meta_path.remove(standalone)

    inspect_debug_window(standalone)
    print("\nRegister constants in IN100 configuration methods")
    inspect_registers(standalone, "beacon.edge_count", "EdgeCount", "convert_to_packet", 0x32EC, 0x0B40)
    inspect_registers(standalone, "beacon.square_wave", "SquareWave", "convert_to_packet", 0x32F4)
    c0 = CompilerModules(args.c0_bundle)
    print("\nRegister constants in the bundled IN100C0 compatibility module")
    inspect_registers(c0, "chip.in100c0.c0_packet", "C0Packet", "packet_edge_count", 0x32EC, 0x32F0, 0x0B40)
    inspect_registers(c0, "chip.in100c0.c0_packet", "C0Packet", "packet_sq_wave", 0x32F4)
    print("\nThe EDGE descriptor carries a source and length. It contains no register address.\n"
          "The IN100C0 configuration uses 0x32EC for edge control, 0x32F0 for the count limit,\n"
          "and 0x32F4 for square-wave configuration. A live GPIO-count address remains unverified.")


if __name__ == "__main__":
    try:
        main()
    except (CheckError, OSError, ValueError, KeyError, AttributeError, ImportError) as error:
        sys.exit(f"Inspection incomplete: {error}")
