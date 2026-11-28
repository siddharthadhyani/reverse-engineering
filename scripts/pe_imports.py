#!/usr/bin/env python3
"""Resolve a PE file's import table: the DLLs and the functions it needs.

The import directory is a list of descriptors, one per DLL. Each descriptor
points at two parallel thunk arrays (the lookup table and the address table)
and at the DLL name. A thunk either names a function through a hint/name
record or sets its top bit to import by ordinal.

Two details trip up hand-rolled readers. RVAs are not file offsets, so every
pointer has to be translated through the section table; and the thunk width
follows the optional-header magic, not the directory size.

Usage:
    python3 scripts/pe_imports.py sample.exe
    python3 scripts/pe_imports.py sample.exe --json
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

IMPORT_INDEX = 1
MAX_DESCRIPTORS = 4096


def cstring(data: bytes, offset: int) -> str:
    if offset < 0 or offset >= len(data):
        return ""
    end = data.find(b"\x00", offset)
    if end < 0:
        end = len(data)
    return data[offset:end].decode("utf-8", "replace")


def read_sections(data: bytes) -> tuple[bool, list[dict], int]:
    if data[:2] != b"MZ":
        raise ValueError("no MZ header; not a PE file")
    (pe_offset,) = struct.unpack_from("<I", data, 0x3C)
    if data[pe_offset : pe_offset + 4] != b"PE\x00\x00":
        raise ValueError(f"no PE signature at 0x{pe_offset:x}")

    (nsections,) = struct.unpack_from("<H", data, pe_offset + 6)
    (opt_size,) = struct.unpack_from("<H", data, pe_offset + 20)
    opt_at = pe_offset + 24
    (magic,) = struct.unpack_from("<H", data, opt_at)
    if magic not in (0x10B, 0x20B):
        raise ValueError(f"unknown optional header magic 0x{magic:x}")
    is_plus = magic == 0x20B

    table_at = opt_at + opt_size
    sections = []
    for index in range(nsections):
        (raw_name, vsize, vaddr, rawsize, raw_ptr, _, _, _, _,
         _) = struct.unpack_from("<8sIIIIIIHHI", data, table_at + index * 40)
        sections.append(
            {
                "name": raw_name.split(b"\x00", 1)[0].decode("utf-8", "replace"),
                "vaddr": vaddr,
                "vsize": vsize,
                "raw_ptr": raw_ptr,
                "raw_size": rawsize,
            }
        )
    return is_plus, sections, opt_at


def rva_to_offset(sections: list[dict], rva: int) -> int | None:
    for section in sections:
        span = max(section["vsize"], section["raw_size"])
        if section["vaddr"] <= rva < section["vaddr"] + span:
            delta = rva - section["vaddr"]
            if delta >= section["raw_size"]:
                return None          # part of the section that is not on disk
            return section["raw_ptr"] + delta
    # Anything below the first section lives in the headers.
    if sections and rva < min(section["vaddr"] for section in sections):
        return rva
    return None


def thunk_name(data: bytes, sections: list[dict], value: int) -> str:
    offset = rva_to_offset(sections, value)
    if offset is None:
        return f"<unreadable rva 0x{value:x}>"
    # Skip the two-byte hint, then read the name.
    return cstring(data, offset + 2)


def imports(data: bytes) -> tuple[list[dict], bool]:
    is_plus, sections, opt_at = read_sections(data)
    dirs_at = opt_at + (112 if is_plus else 96)
    dir_rva, dir_size = struct.unpack_from("<II", data, dirs_at + IMPORT_INDEX * 8)
    if not dir_rva:
        return [], is_plus

    start = rva_to_offset(sections, dir_rva)
    if start is None:
        raise ValueError(f"import directory RVA 0x{dir_rva:x} is not mapped")

    thunk_size = 8 if is_plus else 4
    ordinal_mask = 1 << (63 if is_plus else 31)
    thunk_fmt = "<Q" if is_plus else "<I"

    out: list[dict] = []
    for index in range(MAX_DESCRIPTORS):
        at = start + index * 20
        if at + 20 > len(data):
            break
        original_first, _, _, name_rva, first_thunk = struct.unpack_from("<IIIII", data, at)
        if not any((original_first, name_rva, first_thunk)):
            break

        name_at = rva_to_offset(sections, name_rva)
        dll = cstring(data, name_at) if name_at is not None else f"<rva 0x{name_rva:x}>"
        thunks_at = rva_to_offset(sections, original_first or first_thunk)

        functions: list[dict] = []
        if thunks_at is not None:
            for slot in range(4096):
                where = thunks_at + slot * thunk_size
                if where + thunk_size > len(data):
                    break
                (value,) = struct.unpack_from(thunk_fmt, data, where)
                if value == 0:
                    break
                if value & ordinal_mask:
                    functions.append({"ordinal": value & 0xFFFF, "name": None})
                else:
                    functions.append({"ordinal": None, "name": thunk_name(data, sections, value)})

        out.append({"dll": dll, "functions": functions})
    return out, is_plus


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    table, is_plus = imports(args.binary.read_bytes())
    if not table:
        print("no imports (statically linked, or the directory is empty)", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(table, indent=2))
        return 0

    for entry in table:
        print(f"{entry['dll']}  ({len(entry['functions'])} functions)")
        for func in entry["functions"]:
            label = func["name"] if func["name"] is not None else f"ordinal {func['ordinal']}"
            print(f"    {label}")

    total = sum(len(entry["functions"]) for entry in table)
    print(
        f"\n{total} import(s) from {len(table)} DLL(s), "
        f"{'PE32+' if is_plus else 'PE32'} thunk width",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
