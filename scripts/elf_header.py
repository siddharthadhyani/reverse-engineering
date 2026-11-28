#!/usr/bin/env python3
"""Dump an ELF header and section table using only the standard library.

Usage:
    python3 scripts/elf_header.py /bin/ls
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ELF_TYPES = {1: "REL", 2: "EXEC", 3: "DYN (PIE/shared)", 4: "CORE"}

MACHINES = {
    0x03: "x86",
    0x08: "MIPS",
    0x28: "ARM",
    0x3E: "x86-64",
    0xB7: "AArch64",
    0xF3: "RISC-V",
}

SECTION_TYPES = {
    0: "NULL",
    1: "PROGBITS",
    2: "SYMTAB",
    3: "STRTAB",
    4: "RELA",
    8: "NOBITS",
    9: "REL",
    11: "DYNSYM",
}


def read_elf(path: Path) -> tuple[bytes, dict, bool]:
    data = path.read_bytes()
    if data[:4] != b"\x7fELF":
        raise ValueError(f"{path} is not an ELF file")

    is64 = data[4] == 2
    endian = "<" if data[5] == 1 else ">"
    fmt = endian + ("HHIQQQIHHHHHH" if is64 else "HHIIIIIHHHHHH")
    fields = struct.unpack_from(fmt, data, 16)
    header = {
        "class": "64-bit" if is64 else "32-bit",
        "endian": "little" if endian == "<" else "big",
        "e_type": fields[0],
        "e_machine": fields[1],
        "e_entry": fields[3],
        "e_phoff": fields[4],
        "e_shoff": fields[5],
        "e_shentsize": fields[10],
        "e_shnum": fields[11],
        "e_shstrndx": fields[12],
    }
    return data, header, is64


def read_sections(data: bytes, header: dict, is64: bool) -> list[dict]:
    count = header["e_shnum"]
    offset = header["e_shoff"]
    entsize = header["e_shentsize"]
    if not offset or not count:
        return []

    # ELF64 section headers are 64 bytes, ELF32 ones are 40: the address and
    # offset fields are half the width, so the field offsets differ.
    fmt = "<IIQQQQIIQQ" if is64 else "<IIIIIIIIII"
    raw = [struct.unpack_from(fmt, data, offset + i * entsize) for i in range(count)]

    strtab_index = header["e_shstrndx"]
    names_blob = b""
    if strtab_index < count:
        str_off, str_size = raw[strtab_index][4], raw[strtab_index][5]
        names_blob = data[str_off : str_off + str_size]

    sections = []
    for entry in raw:
        name_off = entry[0]
        end = names_blob.find(b"\x00", name_off) if names_blob else -1
        name = names_blob[name_off:end].decode("utf-8", "replace") if end > 0 else ""
        sections.append(
            {
                "name": name,
                "type": entry[1],
                "addr": entry[3],
                "offset": entry[4],
                "size": entry[5],
            }
        )
    return sections


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args(argv)

    data, header, is64 = read_elf(args.binary)
    print(f"file        {args.binary}")
    print(f"class       {header['class']}, {header['endian']}-endian")
    print(f"type        {ELF_TYPES.get(header['e_type'], header['e_type'])}")
    print(f"machine     {MACHINES.get(header['e_machine'], hex(header['e_machine']))}")
    print(f"entry       0x{header['e_entry']:x}")

    sections = read_sections(data, header, is64)
    if not sections:
        print("\nno section table (stripped or sectionless)")
        return 0

    print(f"\n{'section':<20}{'type':<10}{'address':>14}{'offset':>10}{'size':>10}")
    for sec in sections:
        print(
            f"{sec['name'][:20]:<20}"
            f"{SECTION_TYPES.get(sec['type'], sec['type']):<10}"
            f"{sec['addr']:>14x}{sec['offset']:>10x}{sec['size']:>10x}"
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
