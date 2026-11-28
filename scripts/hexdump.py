#!/usr/bin/env python3
"""Classic offset / hex / ASCII dump, with byte ranges.

Reads only the requested slice, so it works on multi-gigabyte images.

Usage:
    python3 scripts/hexdump.py file.bin
    python3 scripts/hexdump.py file.bin --offset 0x1000 --length 128
    python3 scripts/hexdump.py file.bin --width 8
    python3 scripts/hexdump.py disk.img --offset 0x800 --collapse
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PRINTABLE = set(range(0x20, 0x7F))


def number(text: str) -> int:
    """Accept decimal, 0x-prefixed hex, and kB/MB suffixes."""
    value = text.strip().lower()
    scale = 1
    for suffix, factor in (("kb", 1024), ("mb", 1024**2), ("k", 1024), ("m", 1024**2)):
        if value.endswith(suffix):
            value, scale = value[: -len(suffix)], factor
            break
    return int(value, 0) * scale


def dump(data: bytes, base: int, width: int, collapse: bool = False) -> str:
    lines = []
    zero_run = 0
    for i in range(0, len(data), width):
        chunk = data[i : i + width]
        if collapse and not any(chunk):
            zero_run += 1
            if zero_run > 1:
                if zero_run == 2:
                    lines.append("*")
                continue
        else:
            zero_run = 0
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        hex_part = hex_part.ljust(width * 3 - 1)
        text = "".join(chr(b) if b in PRINTABLE else "." for b in chunk)
        lines.append(f"{base + i:08x}  {hex_part}  |{text}|")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--offset", type=number, default=0)
    parser.add_argument("--length", type=number, default=None)
    parser.add_argument("--width", type=int, default=16)
    parser.add_argument(
        "--collapse",
        action="store_true",
        help="replace repeated all-zero lines with a single *",
    )
    args = parser.parse_args(argv)

    if args.width <= 0:
        print("error: --width must be positive", file=sys.stderr)
        return 1

    size = args.file.stat().st_size
    if args.offset >= size:
        print(
            f"error: offset 0x{args.offset:x} is past end of file (0x{size:x})",
            file=sys.stderr,
        )
        return 1

    limit = size - args.offset
    length = limit if args.length is None else min(args.length, limit)

    with args.file.open("rb") as handle:
        handle.seek(args.offset)
        data = handle.read(length)

    print(dump(data, args.offset, args.width, collapse=args.collapse))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
