#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check three Find My byte roles with the installed macOS IN100 RAM and OTP packers."""

import argparse
import base64
import contextlib
import hashlib
import importlib.abc
import importlib.util
import io
import json
import logging
import marshal
from pathlib import Path
import re
import subprocess
import sys
import zlib


APP = Path("/Applications/NanoBeaconConfigTool/IN100Tools/IN100ConfigTool.app/Contents/MacOS/IN100ConfigTool")
FRAME = re.compile(
    r"1eff(4c00|<REG2f84 2byte 0 0>)1219"
    r"(<(?:REG2f8[012]|I2C1R[012]) 1byte 0 0>)([0-9a-f]{44}0[0-3]00)", re.I,
)


class CheckError(Exception):
    """A diagnostic containing no private config data."""


class CompilerModules(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Load only the vendor compiler and its bundled serial import from its PYZ archive."""

    def __init__(self, executable):
        binary = executable.read_bytes()
        start = binary.find(b"PYZ\0" + importlib.util.MAGIC_NUMBER)
        if start == -1:
            raise CheckError("compiler and Python bytecode versions do not match")
        self.archive = binary[start:]
        offset = int.from_bytes(self.archive[8:12], "big")
        self.entries = dict(marshal.loads(self.archive[offset:]))

    def find_spec(self, fullname, path=None, target=None):
        if fullname.partition(".")[0] in ("beacon", "serial") and fullname in self.entries:
            return importlib.util.spec_from_loader(fullname, self, is_package=self.entries[fullname][0] == 1)
        return None

    def exec_module(self, module):
        if module.__name__ == "beacon.log":
            # The desktop logger creates directories on import. Packing only needs
            # its logger factory, and private CFG diagnostics must stay off disk.
            logger = logging.Logger("offline-in100")
            logger.disabled = True
            module.configure_logger = lambda name="": logger
            return
        _, offset, size = self.entries[module.__name__]
        bytecode = zlib.decompress(self.archive[offset:offset + size])
        exec(marshal.loads(bytecode), module.__dict__)


def verified_key(path):
    labels = {"Private key", "Advertisement key", "Hashed adv key"}
    fields = {}
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            label, separator, value = line.partition(": ")
            if separator and label in labels:
                if label in fields:
                    raise CheckError("duplicate field in a supplied Find My key file")
                fields[label] = base64.b64decode(value.strip(), validate=True)
    if fields.keys() != labels:
        raise CheckError("a supplied Find My key file is missing a key or report hash")
    scalar = fields["Private key"]
    order = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFF16A2E0B8F03E13DD29455C5C2A3D
    if len(scalar) != 28 or not 0 < int.from_bytes(scalar, "big") < order:
        raise CheckError("invalid P-224 private scalar")

    # SEC1 ECPrivateKey with the named secp224r1 curve. Pipe it to the macOS
    # system OpenSSL so no key bytes enter arguments or temporary files.
    private_der = bytes.fromhex("302a020101041c") + scalar + bytes.fromhex("a00706052b81040021")
    proc = subprocess.run(["/usr/bin/openssl", "ec", "-inform", "DER", "-pubout", "-outform", "DER",
                           "-conv_form", "compressed"], input=private_der, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, check=True)
    # SubjectPublicKeyInfo header for id-ecPublicKey, secp224r1, compressed point.
    header = bytes.fromhex("3032301006072a8648ce3d020106052b81040021031e00")
    point = proc.stdout[len(header):]
    if not proc.stdout.startswith(header) or len(point) != 29 or point[0] not in (2, 3):
        raise CheckError("could not derive a compressed P-224 public key")
    public = point[1:]
    if fields["Advertisement key"] != public or fields["Hashed adv key"] != hashlib.sha256(public).digest():
        raise CheckError("private key, advertisement key and report hash disagree")
    return public


def expected_sets(cfg, keys=None):
    sets = cfg["advSet"]
    if len(sets) != 3:
        raise CheckError("expected three advertising sets")
    result = []
    addresses = set()
    layout = None
    for i, adv in enumerate(sets):
        if (adv["id"] != i or adv["addrType"] != "static" or adv["staticAddrGen"]
                or adv["authEn"] or adv["isStandardBle"] != 1 or adv["phyRate"] != "1M"):
            raise CheckError("expected three ordered, unencrypted standard BLE sets with fixed addresses")
        address = bytes.fromhex(adv["bdAddr"])
        if len(address) != 6 or address[0] >> 6 != 3 or address in addresses:
            raise CheckError("expected distinct six-byte static random addresses")
        random_bits = int.from_bytes(address, "big") & ((1 << 46) - 1)
        if random_bits in (0, (1 << 46) - 1):
            raise CheckError("static random address has a reserved random component")
        addresses.add(address)

        payload, = adv["payload"]
        fields = FRAME.fullmatch(payload["data"])
        if fields is None or payload["type"] != 254 or payload["len"] != 31:
            raise CheckError("invalid 31-byte Find My frame, key hint or status position")
        company, token, suffix = fields.groups()
        suffix = bytes.fromhex(suffix)
        if keys is not None:
            # Undo the static-random address bits using the two-bit key hint.
            public = bytes([(address[0] & 0x3f) | (suffix[-2] << 6)]) + address[1:] + suffix[:-2]
            if public != keys[i]:
                raise CheckError(f"set {i + 1} does not match its supplied Find My key")
        gated = company.startswith("<")
        i2c = token.upper().startswith("<I2C")
        if layout is not None and layout != (gated, i2c):
            raise CheckError("all three sets must use the same source and startup gate")
        layout = gated, i2c
        reg = 0x2300 + i if i2c else 0x2f82 - i
        expected_token = f"<I2C1R{i} 1byte 0 0>" if i2c else f"<REG{reg:x} 1byte 0 0>"
        if token.lower() != expected_token.lower():
            raise CheckError("status sources are out of high, middle, low order")
        company_field = [(0x2f84, 2)] if gated else [0x4c, 0x00]
        result.append((address, [0x1e, 0xff, *company_field, 0x12, 0x19, (reg, 1), *suffix]))
    return result


def pack(cfg, expected, ram, beacon_type, pack_words):
    beacon = beacon_type()
    if beacon.load_config(cfg) != (0, "ok"):
        raise CheckError("vendor compiler rejected the config")
    packet = beacon.convert_to_packet(False, ram)
    if len(packet.region3) != 3:
        raise CheckError("compiler did not enable all three sets")
    for adv, (address, expected_frame) in zip(packet.region3, expected):
        table, = adv.packetArray
        if (bytes.fromhex(adv.adv_addr) != address or table.f0_total_len != 31
                or table.f0_header != [0x42] or table.f0_header_len != 2 or table.f0_addr_not_present
                or table.eax_en or table.sync_pattern != 0x8e89bed6):
            raise CheckError("compiled advertising address, radio header or length differs")
        frame = []
        for field in table.f1to7:
            if field.encryption or field.endian or field.msb_lsb_sel:
                raise CheckError("unexpected encoding on compiled payload field")
            if field.data_source == 0:
                literal = bytes.fromhex(field.data)[::-1]
                if len(literal) != field.length:
                    raise CheckError("compiled literal width differs")
                frame.extend(literal)
            elif field.data_source == 0x1f:
                frame.append((field.reg_addr, field.length))
            else:
                raise CheckError("unexpected dynamic source in compiled payload")
        if frame != expected_frame:
            raise CheckError("compiled Find My bytes or ordered source descriptors differ")

    try:
        end, _, _ = pack_words(str(packet), [0] * 256)
    except IndexError:
        raise CheckError("packed image exceeds or cannot fit the 256-word layout") from None
    if not 0 < end <= 256:
        raise CheckError("vendor packer returned an invalid image extent")
    return end


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Run with Python 3.12. Checks only local CFG files and compiler tables. "
        "The check does not open a serial port or program a tag."
    ))
    parser.add_argument("cfg", type=Path, nargs="+", help="three-set CFG file(s), in high/middle/low order within each file")
    parser.add_argument("--compiler", type=Path, default=APP, help="path to the installed IN100ConfigTool executable")
    parser.add_argument("--keys", type=Path, nargs=3, metavar=("HIGH", "MIDDLE", "LOW"),
                        help="also match these .keys files and report hashes to the three encoded identities")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        parser.exit(2, "This version of the IN100 compiler requires Python 3.12.\n")
    try:
        importer = CompilerModules(args.compiler)
        sys.meta_path.insert(0, importer)
        from beacon.beacon import Beacon
        from beacon.beacon_efuse_format import packet_to_raw
    except Exception:
        parser.exit(2, "Could not load the local IN100 compiler. Check --compiler and its Python version.\n")

    try:
        keys = [verified_key(path) for path in args.keys] if args.keys else None
    except (CheckError, OSError, ValueError, subprocess.SubprocessError):
        parser.exit(1, "Could not verify the private/public key and report hash in every supplied .keys file.\n")
    failed = False
    for path in args.cfg:
        try:
            # The vendor can print excerpts from a malformed private config.
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                cfg = json.loads(path.read_bytes())
                expected = expected_sets(cfg, keys)
                ram = pack(cfg, expected, True, Beacon, packet_to_raw)
                otp = pack(cfg, expected, False, Beacon, packet_to_raw)
            identities = "3 matching private identities and report hashes" if keys else "3 distinct identities"
            print(f"{path.name}: {identities}, 31 bytes per set, RAM {ram}/256 words, OTP layout {otp}/256 words")
        except (Exception, SystemExit) as err:
            message = str(err) if isinstance(err, CheckError) else "unreadable or incompatible CFG"
            print(f"{path.name}: {message}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
