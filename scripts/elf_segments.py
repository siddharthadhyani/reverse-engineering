#!/usr/bin/env python3
"""Dump the ELF program header table: the segments the loader maps.

Sections are a link-time view; segments are the runtime view. A section
table can be missing entirely (or lie, in a hand-crafted binary) while the
segments still have to make sense for the kernel to run the file, so this is
the table to trust when the two disagree.

Usage:
    python3 scripts/elf_segments.py /bin/ls
    python3 scripts/elf_segments.py ./sample --json
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

PT_NAMES = {
    0: "NULL",
    1: "LOAD",
    2: "DYNAMIC",
    3: "INTERP",
    4: "NOTE",
    5: "SHLIB",
    6: "PHDR",
    7: "TLS",
    0x6474E550: "GNU_EH_FRAME",
    0x6474E551: "GNU_STACK",
    0x6474E552: "GNU_RELRO",
    0x6474E553: "GNU_PROPERTY",
}

PF_X, PF_W, PF_R = 0x1, 0x2, 0x4


def permissions(flags: int) -> str:
    return "".join(ch if flags & bit else "-" for ch, bit in (("r", PF_R), ("w", PF_W), ("x", PF_X)))


def parse(data: bytes) -> tuple[list[dict], bool]:
    if data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    is64 = data[4] == 2
    endian = "<" if data[5] == 1 else ">"
    fields = struct.unpack_from(
        endian + ("HHIQQQIHHHHHH" if is64 else "HHIIIIIHHHHHH"), data, 16
    )
    phoff, phentsize, phnum = fields[4], fields[8], fields[9]
    if not phoff or not phnum:
        return [], is64

    # p_flags sits in the middle of Elf64_Phdr and near the end of Elf32_Phdr,
    # so the two layouts cannot share one format string.
    fmt = endian + ("IIQQQQQQ" if is64 else "IIIIIIII")
    segments = []
    for index in range(phnum):
        entry = struct.unpack_from(fmt, data, phoff + index * phentsize)
        if is64:
            p_type, p_flags, offset, vaddr, _, filesz, memsz, align = entry
        else:
            p_type, offset, vaddr, _, filesz, memsz, p_flags, align = entry
        segments.append(
            {
                "type": p_type,
                "flags": p_flags,
                "offset": offset,
                "vaddr": vaddr,
                "filesz": filesz,
                "memsz": memsz,
                "align": align,
            }
        )
    return segments, is64


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    segments, _ = parse(args.binary.read_bytes())
    if not segments:
        print("no program header table (relocatable object?)", file=sys.stderr)
        return 1

    if args.json:
        print(
            json.dumps(
                [
                    {
                        "type": PT_NAMES.get(seg["type"], hex(seg["type"])),
                        "permissions": permissions(seg["flags"]),
                        "offset": seg["offset"],
                        "vaddr": seg["vaddr"],
                        "filesz": seg["filesz"],
                        "memsz": seg["memsz"],
                        "align": seg["align"],
                    }
                    for seg in segments
                ],
                indent=2,
            )
        )
        return 0

    print(f"file        {args.binary}")
    print(f"{'type':<14}{'perm':<6}{'offset':>10}{'vaddr':>12}{'filesz':>10}{'memsz':>10}")
    for seg in segments:
        print(
            f"{PT_NAMES.get(seg['type'], hex(seg['type'])):<14}"
            f"{permissions(seg['flags']):<6}"
            f"{seg['offset']:>10x}{seg['vaddr']:>12x}"
            f"{seg['filesz']:>10x}{seg['memsz']:>10x}"
        )

    writable_code = [
        seg
        for seg in segments
        if seg["type"] == 1 and seg["flags"] & PF_X and seg["flags"] & PF_W
    ]
    if writable_code:
        print("\nwarning: a PT_LOAD segment is both writable and executable", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
