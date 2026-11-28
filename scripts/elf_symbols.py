#!/usr/bin/env python3
"""List symbols from an ELF binary's .dynsym and .symtab.

Stripped binaries keep .dynsym (imports and exports) and lose .symtab (locals),
so comparing the two says how much was removed.

Usage:
    python3 scripts/elf_symbols.py /bin/ls
    python3 scripts/elf_symbols.py libfoo.so --undefined
    python3 scripts/elf_symbols.py libfoo.so --sort size
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

SHT_SYMTAB = 2
SHT_DYNSYM = 11

STT = {0: "NOTYPE", 1: "OBJECT", 2: "FUNC", 3: "SECTION", 4: "FILE", 6: "TLS"}
STB = {0: "LOCAL", 1: "GLOBAL", 2: "WEAK"}
SHN_UNDEF = 0


def parse(data: bytes) -> tuple[list[dict], bool]:
    if data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    is64 = data[4] == 2
    endian = "<" if data[5] == 1 else ">"
    fields = struct.unpack_from(
        endian + ("HHIQQQIHHHHHH" if is64 else "HHIIIIIHHHHHH"), data, 16
    )
    shoff, shentsize, shnum = fields[5], fields[10], fields[11]
    if not shoff or not shnum:
        return [], is64

    shfmt = endian + ("IIQQQQIIQQ" if is64 else "IIIIIIIIII")
    headers = [struct.unpack_from(shfmt, data, shoff + i * shentsize) for i in range(shnum)]

    symbols: list[dict] = []
    for header in headers:
        sh_type, sh_offset, sh_size, sh_link, sh_entsize = (
            header[1], header[4], header[5], header[6], header[9]
        )
        if sh_type not in (SHT_SYMTAB, SHT_DYNSYM) or sh_link >= shnum:
            continue
        str_off, str_size = headers[sh_link][4], headers[sh_link][5]
        strings = data[str_off : str_off + str_size]

        entry_size = sh_entsize or (24 if is64 else 16)
        count = sh_size // entry_size
        # Elf64_Sym is name, info, other, shndx, value, size; Elf32_Sym puts
        # value and size before info. Reading 32-bit entries with the 64-bit
        # order silently swaps the bind/type nibbles with the symbol value.
        symfmt = endian + ("IBBHQQ" if is64 else "IIIBBH")
        for index in range(count):
            fields_sym = struct.unpack_from(symfmt, data, sh_offset + index * entry_size)
            if is64:
                name_at, info, other, shndx, value, size = fields_sym
            else:
                name_at, value, size, info, other, shndx = fields_sym
            end = strings.find(b"\x00", name_at)
            name = strings[name_at:end].decode("utf-8", "replace") if end > 0 else ""
            if not name:
                continue
            symbols.append(
                {
                    "table": "dynsym" if sh_type == SHT_DYNSYM else "symtab",
                    "name": name,
                    "type": STT.get(info & 0xF, "OTHER"),
                    "bind": STB.get(info >> 4, "OTHER"),
                    "value": value,
                    "size": size,
                    "undef": shndx == SHN_UNDEF,
                }
            )
    return symbols, is64


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--undefined", action="store_true", help="only imports")
    parser.add_argument("--defined", action="store_true", help="only defined symbols")
    parser.add_argument("--grep", help="substring filter")
    parser.add_argument(
        "--sort",
        choices=("name", "size", "value", "table"),
        default="name",
        help="order rows by name (undefined first), size, address or table",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    symbols, is64 = parse(args.binary.read_bytes())
    if not symbols:
        print("no symbol tables found (fully stripped?)", file=sys.stderr)
        return 1

    selected = symbols
    if args.undefined:
        selected = [s for s in selected if s["undef"]]
    if args.defined:
        selected = [s for s in selected if not s["undef"]]
    if args.grep:
        selected = [s for s in selected if args.grep.lower() in s["name"].lower()]

    order = {
        "name": lambda s: (s["undef"], s["name"]),
        "size": lambda s: (-s["size"], s["name"]),
        "value": lambda s: (s["value"], s["name"]),
        "table": lambda s: (s["table"], s["name"]),
    }[args.sort]

    if args.json:
        rows = [
            {
                "table": sym["table"],
                "bind": sym["bind"],
                "type": sym["type"],
                "value": sym["value"],
                "size": sym["size"],
                "undefined": sym["undef"],
                "name": sym["name"],
            }
            for sym in sorted(selected, key=order)
        ]
        print(json.dumps(rows, indent=2))
        return 0

    print(f"{'table':<8}{'bind':<8}{'type':<9}{'value':>12}{'size':>7}  name")
    for sym in sorted(selected, key=order):
        print(
            f"{sym['table']:<8}{sym['bind']:<8}{sym['type']:<9}"
            f"{sym['value']:>12x}{sym['size']:>7}  {sym['name']}"
        )

    kinds = {}
    for sym in symbols:
        kinds[sym["table"]] = kinds.get(sym["table"], 0) + 1
    summary = ", ".join(f"{k}: {v}" for k, v in sorted(kinds.items()))
    print(f"\n{len(selected)} shown of {len(symbols)} ({summary})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
