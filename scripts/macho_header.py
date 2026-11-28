#!/usr/bin/env python3
"""Dump a Mach-O header, its load commands, and optionally its sections.

Handles thin 32/64-bit binaries and fat (universal) archives, in which case every
slice is described.

Usage:
    python3 scripts/macho_header.py /bin/ls
    python3 scripts/macho_header.py /usr/bin/python3 --sections
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

CPU_TYPES = {
    7: "x86",
    0x01000007: "x86-64",
    12: "arm",
    0x0100000C: "arm64",
    0x0200000C: "arm64_32",
}

FILE_TYPES = {
    1: "OBJECT",
    2: "EXECUTE",
    3: "FVMLIB",
    4: "CORE",
    5: "PRELOAD",
    6: "DYLIB",
    7: "DYLINKER",
    8: "BUNDLE",
    9: "DYLIB_STUB",
    10: "DSYM",
    11: "KEXT_BUNDLE",
}

LOAD_COMMANDS = {
    0x1: "LC_SEGMENT",
    0x2: "LC_SYMTAB",
    0x3: "LC_SYMSEG",
    0x4: "LC_THREAD",
    0x5: "LC_UNIXTHREAD",
    0x6: "LC_LOADFVMLIB",
    0xB: "LC_DYSYMTAB",
    0xC: "LC_LOAD_DYLIB",
    0xD: "LC_ID_DYLIB",
    0xE: "LC_LOAD_DYLINKER",
    0xF: "LC_ID_DYLINKER",
    0x19: "LC_SEGMENT_64",
    0x1B: "LC_UUID",
    0x21: "LC_ENCRYPTION_INFO",
    0x24: "LC_VERSION_MIN_MACOSX",
    0x25: "LC_VERSION_MIN_IPHONEOS",
    0x27: "LC_DYLD_ENVIRONMENT",
    0x1D: "LC_CODE_SIGNATURE",
    0x1E: "LC_SEGMENT_SPLIT_INFO",
    0x22: "LC_DYLD_INFO",
    0x80000022: "LC_DYLD_INFO_ONLY",
    0x80000028: "LC_MAIN",
    0x8000001C: "LC_RPATH",
    0x80000027: "LC_DYLD_ENVIRONMENT",
    0x8000001F: "LC_REEXPORT_DYLIB",
    0x26: "LC_FUNCTION_STARTS",
    0x29: "LC_DATA_IN_CODE",
    0x2A: "LC_SOURCE_VERSION",
    0x2B: "LC_DYLIB_CODE_SIGN_DRS",
    0x2C: "LC_ENCRYPTION_INFO_64",
    0x2D: "LC_LINKER_OPTION",
    0x2E: "LC_LINKER_OPTIMIZATION_HINT",
    0x80000033: "LC_DYLD_EXPORTS_TRIE",
    0x80000034: "LC_DYLD_CHAINED_FIXUPS",
    0x32: "LC_BUILD_VERSION",
}

THIN_MAGICS = {
    b"\xce\xfa\xed\xfe": (False, "<"),
    b"\xcf\xfa\xed\xfe": (True, "<"),
    b"\xfe\xed\xfa\xce": (False, ">"),
    b"\xfe\xed\xfa\xcf": (True, ">"),
}

FAT_MAGICS = {b"\xca\xfe\xba\xbe": (False, ">"), b"\xca\xfe\xba\xbf": (True, ">")}


def cstring(raw: bytes) -> str:
    return raw.split(b"\x00", 1)[0].decode("utf-8", "replace")


def slices(data: bytes) -> list[tuple[int, int, str, int]]:
    """Return (offset, size, label, cputype) for each architecture slice."""
    magic = data[:4]
    if magic in FAT_MAGICS:
        is64, endian = FAT_MAGICS[magic]
        (count,) = struct.unpack_from(endian + "I", data, 4)
        entry_size = 32 if is64 else 20
        out = []
        for i in range(count):
            base = 8 + i * entry_size
            if is64:
                cputype, _, offset, size, _, _ = struct.unpack_from(
                    endian + "iiQQII", data, base
                )
            else:
                cputype, _, offset, size, _ = struct.unpack_from(
                    endian + "iiIII", data, base
                )
            out.append((offset, size, CPU_TYPES.get(cputype, hex(cputype)), cputype))
        return out
    return [(0, len(data), "thin", 0)]


def describe(data: bytes, offset: int, size: int, label: str, show_sections: bool = False) -> None:
    magic = data[offset : offset + 4]
    if magic not in THIN_MAGICS:
        print(f"  [not a Mach-O slice: magic {magic.hex()}]")
        return

    is64, endian = THIN_MAGICS[magic]
    if is64:
        _, cputype, _, filetype, ncmds, sizeofcmds, flags, _ = struct.unpack_from(
            endian + "IiiIIIII", data, offset
        )
        header_size = 32
    else:
        _, cputype, _, filetype, ncmds, sizeofcmds, flags = struct.unpack_from(
            endian + "IiiIIII", data, offset
        )
        header_size = 28

    print(f"  slice      {label} ({'64-bit' if is64 else '32-bit'}, "
          f"{'little' if endian == '<' else 'big'}-endian)")
    print(f"  cputype    {CPU_TYPES.get(cputype, hex(cputype))}")
    print(f"  filetype   {FILE_TYPES.get(filetype, filetype)}")
    print(f"  flags      0x{flags:x}"
          + ("  MH_PIE" if flags & 0x200000 else "")
          + ("  MH_NOUNDEFS" if flags & 0x1 else ""))
    print(f"  commands   {ncmds} ({sizeofcmds} bytes)")

    position = offset + header_size
    end = position + sizeofcmds
    printed: list[str] = []

    for _ in range(ncmds):
        if position + 8 > min(end, len(data)):
            print("  [load commands truncated]")
            break
        cmd, cmdsize = struct.unpack_from(endian + "II", data, position)
        if cmdsize < 8:
            print(f"  [invalid cmdsize {cmdsize}; stopping]")
            break
        name = LOAD_COMMANDS.get(cmd, f"LC_0x{cmd:x}")

        if name in ("LC_SEGMENT_64", "LC_SEGMENT"):
            body = data[position : position + cmdsize]
            if name == "LC_SEGMENT_64":
                segname = cstring(body[8:24])
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from(
                    endian + "QQQQ", body, 24
                )
                initprot = struct.unpack_from(endian + "i", body, 60)[0]
                nsects, segflags = struct.unpack_from(endian + "II", body, 64)
                section_base, section_size = 72, 80
            else:
                segname = cstring(body[8:24])
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from(
                    endian + "IIII", body, 24
                )
                initprot = struct.unpack_from(endian + "i", body, 44)[0]
                nsects, segflags = struct.unpack_from(endian + "II", body, 48)
                section_base, section_size = 56, 68

            prot = "".join(ch if initprot & bit else "-"
                           for ch, bit in (("r", 1), ("w", 2), ("x", 4)))
            print(f"    segment {segname:<16} prot {prot} vm 0x{vmaddr:x} "
                  f"size 0x{vmsize:x} file 0x{fileoff:x} ({filesize} bytes) "
                  f"sections {nsects}")
            printed.append(name)

            if show_sections and nsects and section_base + nsects * section_size <= cmdsize:
                for i in range(nsects):
                    start = position + section_base + i * section_size
                    sect = data[start : start + section_size]
                    sectname = cstring(sect[0:16])
                    addr, sec_size = struct.unpack_from(endian + "QQ", sect, 32) \
                        if is64 else struct.unpack_from(endian + "II", sect, 32)
                    print(f"      section {sectname:<20} addr 0x{addr:x} "
                          f"size 0x{sec_size:x}")
        elif name in ("LC_MAIN",):
            (entryoff,) = struct.unpack_from(endian + "Q", data, position + 8)
            print(f"    entry point file offset 0x{entryoff:x}")
        elif name in ("LC_LOAD_DYLIB", "LC_ID_DYLIB", "LC_RPATH"):
            name_offset = struct.unpack_from(endian + "I", data, position + 8)[0]
            print(f"    {cstring(data[position + name_offset : position + cmdsize])}")
        elif name == "LC_UUID":
            raw = data[position + 8 : position + 24]
            uuid = "-".join(
                [raw[0:4].hex(), raw[4:6].hex(), raw[6:8].hex(),
                 raw[8:10].hex(), raw[10:16].hex()]
            )
            print(f"    uuid {uuid}")
        else:
            printed.append(name)

        position += cmdsize

    counted: dict[str, int] = {}
    for item in printed:
        counted[item] = counted.get(item, 0) + 1
    if counted:
        summary = ", ".join(f"{k} x{v}" for k, v in sorted(counted.items()))
        print(f"  other      {summary}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--sections", action="store_true", help="list sections too")
    args = parser.parse_args(argv)

    data = args.binary.read_bytes()
    if data[:4] not in THIN_MAGICS and data[:4] not in FAT_MAGICS:
        raise ValueError(f"{args.binary} is not a Mach-O file (magic {data[:4].hex()})")

    print(f"file       {args.binary}")
    for offset, size, label, _ in slices(data):
        describe(data, offset, size, label, show_sections=args.sections)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
