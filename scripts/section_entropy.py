#!/usr/bin/env python3
"""Report Shannon entropy per ELF section.

High entropy in a PROGBITS section is a cheap hint at compression or
encryption (packers, embedded payloads). Rough guide, in bits per byte:

    0.0 - 4.0   structured data: machine code, tables, text
    4.0 - 6.5   mixed data, often compressed metadata
    6.5 - 7.5   compressed or obfuscated
    7.5 - 8.0   encrypted, or already-compressed payload

Usage:
    python3 scripts/section_entropy.py /bin/ls --threshold 6.5
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path

SHT_PROGBITS = 1
SHT_NOBITS = 8


def shannon(data: bytes) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    total = len(data)
    value = -sum((n / total) * math.log2(n / total) for n in counts.values())
    # A single distinct value sums to -0.0, which formats as "-0.000".
    return value if value > 0.0 else 0.0


def load_sections(path: Path) -> tuple[list[dict], bytes]:
    data = path.read_bytes()
    if data[:4] != b"\x7fELF":
        raise ValueError(f"{path} is not an ELF file")

    is64 = data[4] == 2
    endian = "<" if data[5] == 1 else ">"
    _, _, _, _, _, shoff, _, _, _, _, shentsize, shnum, shstrndx = struct.unpack_from(
        endian + ("HHIQQQIHHHHHH" if is64 else "HHIIIIIHHHHHH"), data, 16
    )
    if not shoff or shnum == 0:
        return [], data

    fmt = endian + ("IIQQQQIIQQ" if is64 else "IIIIIIIIII")
    raw = [struct.unpack_from(fmt, data, shoff + i * shentsize) for i in range(shnum)]

    names = b""
    if shstrndx < shnum:
        start, size = raw[shstrndx][4], raw[shstrndx][5]
        names = data[start : start + size]

    sections = []
    for entry in raw:
        name_at = entry[0]
        end = names.find(b"\x00", name_at) if names else -1
        sections.append(
            {
                "name": names[name_at:end].decode("utf-8", "replace") if end > 0 else "",
                "type": entry[1],
                "offset": entry[4],
                "size": entry[5],
            }
        )
    return sections, data


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="only list sections at or above this entropy",
    )
    parser.add_argument(
        "--min-size",
        type=lambda text: int(text, 0),
        default=0,
        help="ignore sections smaller than this many bytes",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    sections, data = load_sections(args.binary)
    if not sections:
        print("no section table; nothing to scan", file=sys.stderr)
        return 1

    rows = []
    for sec in sections:
        if sec["type"] == SHT_NOBITS or sec["size"] == 0:
            continue
        # Tiny sections are noise: a 20-byte section can score 8.0 by chance.
        if sec["size"] < args.min_size:
            continue
        blob = data[sec["offset"] : sec["offset"] + sec["size"]]
        score = shannon(blob)
        if args.threshold is not None and score < args.threshold:
            continue
        rows.append((score, sec))

    rows.sort(reverse=True)
    if args.json:
        print(
            json.dumps(
                [
                    {"section": sec["name"], "size": sec["size"],
                     "entropy": round(score, 6)}
                    for score, sec in rows
                ],
                indent=2,
            )
        )
        return 0

    print(f"{'section':<22}{'size':>10}  {'entropy':>7}")
    for score, sec in rows:
        print(f"{sec['name'][:22]:<22}{sec['size']:>10}  {score:>7.3f}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, struct.error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
