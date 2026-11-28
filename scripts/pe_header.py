#!/usr/bin/env python3
"""Dump PE (Windows) headers and the section table.

Follows e_lfanew rather than fixed offsets, and handles both PE32 and PE32+,
whose optional headers differ in size and image-base width.

Usage:
    python3 scripts/pe_header.py sample.exe
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

MACHINES = {
    0x14C: "x86",
    0x8664: "x86-64",
    0x1C0: "ARM",
    0xAA64: "ARM64",
}

CHARACTERISTICS = [
    (0x0002, "EXECUTABLE_IMAGE"),
    (0x0020, "LARGE_ADDRESS_AWARE"),
    (0x0100, "32BIT_MACHINE"),
    (0x2000, "DLL"),
]

SECTION_FLAGS = [
    (0x00000020, "CODE"),
    (0x00000040, "INITIALIZED_DATA"),
    (0x00000080, "UNINITIALIZED_DATA"),
    (0x20000000, "MEM_EXECUTE"),
    (0x40000000, "MEM_READ"),
    (0x80000000, "MEM_WRITE"),
]


def flags(value: int, table: list[tuple[int, str]]) -> str:
    names = [name for bit, name in table if value & bit]
    return " ".join(names) if names else "-"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args(argv)

    data = args.binary.read_bytes()
    if data[:2] != b"MZ":
        raise ValueError(f"{args.binary} has no MZ header; not a PE file")

    (pe_offset,) = struct.unpack_from("<I", data, 0x3C)
    if data[pe_offset : pe_offset + 4] != b"PE\x00\x00":
        raise ValueError(f"no PE signature at 0x{pe_offset:x}")

    machine, nsections, timestamp, _, _, opt_size, chars = struct.unpack_from(
        "<HHIIIHH", data, pe_offset + 4
    )
    opt_at = pe_offset + 24
    (magic,) = struct.unpack_from("<H", data, opt_at)
    is_plus = magic == 0x20B
    if magic not in (0x10B, 0x20B):
        raise ValueError(f"unknown optional header magic 0x{magic:x}")

    (entry,) = struct.unpack_from("<I", data, opt_at + 16)
    if is_plus:
        (image_base,) = struct.unpack_from("<Q", data, opt_at + 24)
        dirs_at = opt_at + 112
    else:
        (image_base,) = struct.unpack_from("<I", data, opt_at + 28)
        dirs_at = opt_at + 96

    print(f"file        {args.binary}")
    print(f"format      {'PE32+' if is_plus else 'PE32'}")
    print(f"machine     {MACHINES.get(machine, hex(machine))}")
    print(f"timestamp   {timestamp} (0x{timestamp:x})")
    print(f"image base  0x{image_base:x}   entry RVA 0x{entry:x}")
    print(f"flags       {flags(chars, CHARACTERISTICS)}")

    dirs = []
    for index, name in enumerate(
        ("export", "import", "resource", "exception", "security", "relocation")
    ):
        rva, size = struct.unpack_from("<II", data, dirs_at + index * 8)
        if rva:
            dirs.append(f"{name}@0x{rva:x}({size})")
    if dirs:
        print(f"directories {', '.join(dirs)}")

    table_at = opt_at + opt_size
    print(f"\n{'section':<10}{'vaddr':>10}{'vsize':>10}{'raw':>10}{'rawsize':>10}  flags")
    for i in range(nsections):
        start = table_at + i * 40
        (raw_name, vsize, vaddr, rawsize, raw_ptr, _, _, _, _,
         sect_chars) = struct.unpack_from("<8sIIIIIIHHI", data, start)
        name = raw_name.split(b"\x00", 1)[0].decode("utf-8", "replace")
        print(
            f"{name:<10}{vaddr:>10x}{vsize:>10x}{raw_ptr:>10x}{rawsize:>10x}  "
            f"{flags(sect_chars, SECTION_FLAGS)}"
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
