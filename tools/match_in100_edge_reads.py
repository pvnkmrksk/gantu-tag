#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare recorded 32-bit register reads with the native 24-bit GPIO edge count.

CSV header: edge_hex,0xAAAA,0xBBBB,... (one column per register address).
Each row is one paused input plateau. Use the numeric words returned by the
vendor debugger, rather than the byte stream on the serial wire.
"""

import argparse
import csv
from pathlib import Path


def hex_value(text, bits):
    value = int(text.strip(), 16)
    if not 0 <= value < 1 << bits:
        raise ValueError(f"{text!r} is outside the unsigned {bits}-bit range")
    return value


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.reader(stream)
        header = next(reader, [])
        if len(header) < 2 or header[0].strip() != "edge_hex":
            raise ValueError("expected edge_hex and one or more hexadecimal address columns")
        addresses = [hex_value(col, 16) for col in header[1:]]
        if len(addresses) != len(set(addresses)):
            raise ValueError("each register address must have a distinct column")
        edges = []
        words = {address: [] for address in addresses}
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"row {reader.line_num} has an unexpected number of columns")
            edges.append(hex_value(row[0], 24))
            for address, cell in zip(addresses, row[1:]):
                words[address].append(hex_value(cell, 32))
    if len(set(edges)) < 2:
        raise ValueError("at least two distinct observed counts are needed")
    return edges, words


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("readings", type=Path)
    args = parser.parse_args()
    try:
        edges, words = read_csv(args.readings)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"Incomplete capture: {error}\n")

    # Compare each numeric bit lane independently of byte order on the UART wire.
    expected = [bytes((edge >> shift) & 0xff for edge in edges) for shift in (0, 8, 16)]
    if any(len(set(lane)) == 1 for lane in expected):
        print("Limited evidence: at least one native byte never changed.")
    if len(set(edges)) == len(edges):
        print("No repeated count: add a second read during a no-pulse hold.")

    matches = 0
    for address, readings in words.items():
        lanes = [bytes((word >> shift) & 0xff for word in readings) for shift in (0, 8, 16, 24)]
        for middle in range(4):
            if lanes[middle] != expected[1] or len(set(expected[1])) == 1:
                continue
            layouts = []
            for step in (1, -1):
                low, high = middle - step, middle + step
                if 0 <= low < 4 and 0 <= high < 4 and lanes[low] == expected[0] and lanes[high] == expected[2]:
                    layouts.append(f"LOW/MIDDLE/HIGH at numeric byte lanes {low}/{middle}/{high}")
            detail = " or ".join(layouts) if layouts else "middle byte only"
            print(f"0x{address:04X} bits [{middle * 8 + 7}:{middle * 8}] matched every observation ({detail}).")
            matches += 1
    if not matches:
        print("No changing middle-byte match in the supplied register words.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
